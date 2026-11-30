import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, call, patch


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self.ui = MagicMock()
        self.mixer = MagicMock()
        self.channels = MagicMock()
        self.midi = MagicMock()
        self.general = MagicMock()
        self.patterns = MagicMock()
        self.plugins = MagicMock()
        self.transport = MagicMock()
        self.general.getVersion.return_value = 41
        self.midi.FPT_Save = 92
        self.midi.FPT_F8 = 67
        self.midi.FPT_F4 = 63
        self.midi.GT_Global = 8
        self.midi.GT_Cannot = -1
        self.transport.globalTransport.return_value = 8
        self.visible = set()
        self.focus = None
        self.ui.getVisible.side_effect = lambda window: window in self.visible
        self.ui.getFocused.side_effect = lambda window: window == self.focus
        self.ui.showWindow.side_effect = self.visible.add
        self.ui.hideWindow.side_effect = self.visible.discard
        self.ui.setFocused.side_effect = self.set_focus
        modules = {
            "ui": self.ui, "mixer": self.mixer, "channels": self.channels,
            "midi": self.midi, "general": self.general, "patterns": self.patterns,
            "plugins": self.plugins, "transport": self.transport,
        }
        spec = importlib.util.spec_from_file_location(
            "tempopad", Path(__file__).with_name("device_TempoPAD_C16_MK2_Mixer.py")
        )
        self.script = importlib.util.module_from_spec(spec)
        with patch.dict("sys.modules", modules):
            spec.loader.exec_module(self.script)

    def set_focus(self, window):
        self.focus = window

    def send(self, status, cc, value):
        event = SimpleNamespace(status=status, data1=cc, data2=value,
                                handled=False, pmeFlags=42)
        self.script.OnMidiMsg(event)
        return event

    def press(self, cc):
        self.assertTrue(self.send(0xBF, cc, 127).handled)
        self.assertTrue(self.send(0xBF, cc, 0).handled)

    def test_workspace_layout_idempotence_and_browser(self):
        self.visible.add(4)
        for cc, expected, focus in ((102, {0, 1, 4}, 0),
                                     (103, {3, 4}, 3), (104, {2, 4}, 2)):
            with self.subTest(cc=cc):
                self.press(cc)
                self.press(cc)
                self.assertEqual(self.visible, expected)
                self.assertEqual(self.focus, 1 if cc == 102 else focus)
        self.assertTrue(self.send(0xBF, 105, 127).handled)
        self.assertNotIn(4, self.visible)
        self.assertTrue(self.send(0xBF, 105, 0).handled)
        self.assertIn(4, self.visible)
        self.assertEqual(self.focus, 2)

    def test_channel_mixer_workspace_focuses_both_and_alternates_final_focus(self):
        self.press(102)
        self.assertEqual(self.visible, {0, 1})
        self.assertEqual(self.ui.setFocused.call_args_list, [call(1), call(0)])
        self.assertEqual(self.focus, 0)

        self.press(102)
        self.assertEqual(
            self.ui.setFocused.call_args_list,
            [call(1), call(0), call(0), call(1)],
        )
        self.assertEqual(self.focus, 1)

        self.press(102)
        self.assertEqual(
            self.ui.setFocused.call_args_list,
            [call(1), call(0), call(0), call(1), call(1), call(0)],
        )
        self.assertEqual(self.focus, 0)

    def test_clean_restores_last_workspace_or_infers(self):
        self.visible.update((2, 4))
        self.press(109)
        self.assertEqual(self.visible, {2, 4})
        self.press(102)
        self.visible.update((2, 3))
        self.press(109)
        self.assertEqual(self.visible, {0, 1, 4})
        self.assertEqual(self.focus, 0)
        self.ui.setHintMsg.assert_any_call(
            "TempoPAD: Workspace restored; plugin windows cannot be closed by the MIDI API"
        )

    def test_instrument_only_opens_valid_selected_plugin(self):
        self.channels.selectedChannel.return_value = 3
        self.plugins.isValid.return_value = True
        self.press(106)
        self.channels.showEditor.assert_called_once_with(3, 1)
        self.channels.focusEditor.assert_called_once_with(3)
        self.channels.selectedChannel.return_value = -1
        self.press(106)
        self.channels.showEditor.assert_called_once()
        self.ui.setHintMsg.assert_any_call("TempoPAD: No supported instrument plugin is selected")

    def test_unsupported_window_actions_are_handled_no_ops(self):
        self.visible.update((1, 2, 4))
        for cc in (107, 108):
            self.press(cc)
        self.assertEqual(self.visible, {1, 2, 4})
        self.ui.hideWindow.assert_not_called()
        self.ui.showWindow.assert_not_called()

    def test_project_actions_and_press_gating(self):
        for cc in range(110, 115):
            self.assertTrue(self.send(0xBF, cc, 0).handled)
            self.assertTrue(self.send(0xBF, cc, 64).handled)
            self.assertTrue(self.send(0xBF, cc, 127).handled)
            self.assertTrue(self.send(0xBF, cc, 127).handled)
            self.assertTrue(self.send(0xBF, cc, 0).handled)
        self.general.undoUp.assert_called_once_with()
        self.general.undoDown.assert_called_once_with()
        self.assertEqual(self.transport.globalTransport.call_args_list, [
            call(92, 1, 42, 8), call(67, 1, 42, 8), call(63, 1, 42, 8)
        ])

    def test_clone_and_sparse_pattern_navigation(self):
        self.patterns.patternNumber.return_value = 7
        self.patterns.getPatternGroupCount.return_value = 2
        self.patterns.getPatternsInGroup.side_effect = lambda group: {
            -1: (1, 7), 0: (3, 12), 1: (5,)
        }[group]
        self.press(115)
        self.patterns.clonePattern.assert_called_once_with(7)
        self.press(116)
        self.press(117)
        self.assertEqual(self.patterns.jumpToPattern.call_args_list, [call(5), call(12)])
        self.patterns.patternNumber.return_value = 1
        self.press(116)
        self.patterns.patternNumber.return_value = 12
        self.press(117)
        self.assertEqual(self.patterns.jumpToPattern.call_count, 2)

    def test_older_api_and_rejected_command_report_limitations(self):
        self.general.getVersion.return_value = 24
        self.press(115)
        self.press(116)
        self.patterns.clonePattern.assert_not_called()
        self.patterns.jumpToPattern.assert_not_called()
        self.transport.globalTransport.return_value = -1
        self.press(112)
        self.ui.setHintMsg.assert_any_call(
            "TempoPAD: FL Studio could not perform the requested command"
        )

    def test_other_messages_pass_through_and_existing_fader_works(self):
        self.assertFalse(self.send(0xBF, 118, 127).handled)
        self.assertFalse(self.send(0x9F, 102, 127).handled)
        self.focus = 0
        self.assertFalse(self.send(0xB0, 102, 127).handled)
        self.assertTrue(self.send(0xB0, 37, 127).handled)
        self.mixer.setTrackVolume.assert_called_once_with(1, 1, self.midi.PIM_AlwaysPickup)

    def test_existing_banking_encoder_and_rack_button(self):
        self.focus = 0
        self.mixer.trackCount.return_value = 128
        self.mixer.getTrackPan.return_value = 0
        self.assertTrue(self.send(0xB0, 9, 65).handled)
        self.assertEqual(self.script.frame_start, 3)
        self.ui.miDisplayRect.assert_called_with(3, 6, self.midi.MaxInt)
        self.assertTrue(self.send(0xB0, 13, 65).handled)
        self.mixer.setTrackPan.assert_called_once_with(3, 1 / 64)
        self.focus = 1
        self.channels.channelCount.return_value = 8
        self.assertTrue(self.send(0xB0, 61, 127).handled)
        self.assertTrue(self.send(0xB0, 61, 127).handled)
        self.assertTrue(self.send(0xB0, 61, 0).handled)
        self.channels.muteChannel.assert_called_once_with(0)
        self.transport.globalTransport.assert_not_called()

    def test_overlay_frames_are_refreshed_before_expiring(self):
        self.channels.channelCount.return_value = 4
        self.focus = 0
        with patch.object(self.script.time, "monotonic", side_effect=(10.0, 11.9, 12.1)):
            self.script.OnInit()
            self.assertEqual(self.ui.miDisplayRect.call_count, 1)
            self.assertEqual(self.ui.crDisplayRect.call_count, 1)

            self.script.OnIdle()
            self.assertEqual(self.ui.miDisplayRect.call_count, 1)
            self.assertEqual(self.ui.crDisplayRect.call_count, 1)

            self.script.OnIdle()
            self.assertEqual(self.ui.miDisplayRect.call_count, 2)
            self.assertEqual(self.ui.crDisplayRect.call_count, 2)

    def test_only_the_focused_view_keeps_its_mapping_frame(self):
        self.channels.channelCount.return_value = 4
        self.focus = 0
        with patch.object(self.script.time, "monotonic",
                          side_effect=(20.0, 20.1, 20.2, 20.3)):
            self.script.OnInit()
            self.ui.miDisplayRect.assert_called_with(1, 4, self.midi.MaxInt)
            self.ui.crDisplayRect.assert_called_with(
                0, 0, 0, 1, 0, self.midi.CR_HighlightChannelName
            )

            self.focus = 1
            self.script.OnIdle()
            self.ui.miDisplayRect.assert_called_with(1, 4, 0)
            self.ui.crDisplayRect.assert_called_with(
                0, 0, 0, 4, self.midi.MaxInt, self.midi.CR_HighlightChannelName
            )

            self.focus = 0
            self.script.OnIdle()
            self.ui.miDisplayRect.assert_called_with(1, 4, self.midi.MaxInt)
            self.ui.crDisplayRect.assert_called_with(
                0, 0, 0, 1, 0, self.midi.CR_HighlightChannelName
            )

            self.focus = 2
            self.script.OnIdle()
            self.ui.miDisplayRect.assert_called_with(1, 4, 0)
            self.ui.crDisplayRect.assert_called_with(
                0, 0, 0, 1, 0, self.midi.CR_HighlightChannelName
            )


if __name__ == "__main__":
    unittest.main()
