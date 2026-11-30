# name=Synido TempoPAD C16 MK2 Mixer

import channels
import general
import midi
import mixer
import patterns
import plugins
import time
import transport
import ui


FRAME_SIZE = 4
OVERLAY_REFRESH_SECONDS = 2.0
MIDI_CHANNEL_STATUS = 0xB0
SHORTCUT_CHANNEL_STATUS = 0xBF
SHORTCUT_CCS = range(102, 118)
BANK_CC = 9
STEREO_CC = 10
PAN_CCS = (13, 14, 15, 16)
FADER_CCS = (37, 38, 39, 40)
MUTE_CCS = (61, 64, 67, 70)
SOLO_CCS = (62, 65, 68, 71)
ARM_CCS = (63, 66, 69, 72)

frame_start = 1
rack_start = 0
rack_view_state = None
pressed_buttons = set()
pressed_shortcuts = set()
last_workspace = None
last_overlay_refresh = None
last_channel_mixer_focus = None

WORKSPACE_WINDOWS = {
    102: ((1, 0), 0),
    103: ((3,), 3),
    104: ((2,), 2),
}


def unavailable(message):
    ui.setHintMsg("TempoPAD: " + message)
    print("TempoPAD: " + message)


def activate_workspace(workspace, remember=False, alternate_focus=False):
    global last_channel_mixer_focus, last_workspace

    visible, focus = WORKSPACE_WINDOWS[workspace]
    for window in (0, 1, 2, 3):
        if window not in visible:
            ui.hideWindow(window)
    for window in visible:
        ui.showWindow(window)
    if workspace == 102 and alternate_focus:
        focus_order = visible
        if last_channel_mixer_focus == focus_order[-1]:
            focus_order = tuple(reversed(focus_order))
        for window in focus_order:
            ui.setFocused(window)
        last_channel_mixer_focus = focus_order[-1]
    elif workspace == 102:
        ui.setFocused(
            last_channel_mixer_focus if last_channel_mixer_focus is not None else focus
        )
    else:
        ui.setFocused(focus)
    if remember:
        last_workspace = workspace


def inferred_workspace():
    for window, workspace in ((0, 102), (1, 102), (3, 103), (2, 104)):
        if ui.getFocused(window):
            return workspace
    for window, workspace in ((2, 104), (3, 103), (0, 102), (1, 102)):
        if ui.getVisible(window):
            return workspace
    return 104


def global_command(command, event):
    result = transport.globalTransport(command, 1, event.pmeFlags, midi.GT_Global)
    if result == midi.GT_Cannot:
        unavailable("FL Studio could not perform the requested command")


def navigate_pattern(direction):
    if general.getVersion() < 28:
        unavailable("Pattern navigation requires MIDI API version 28")
        return
    existing = set()
    for group in range(-1, patterns.getPatternGroupCount()):
        existing.update(patterns.getPatternsInGroup(group))
    current = patterns.patternNumber()
    candidates = [number for number in existing if (number - current) * direction > 0]
    if candidates:
        patterns.jumpToPattern(min(candidates) if direction > 0 else max(candidates))


def handle_shortcut(cc, event):
    if cc in WORKSPACE_WINDOWS:
        activate_workspace(cc, remember=True, alternate_focus=(cc == 102))
        ui.setHintMsg("TempoPAD: plugin windows are not closed by workspace changes")
    elif cc == 106:
        channel = channels.selectedChannel(1)
        if channel >= 0 and plugins.isValid(channel):
            channels.showEditor(channel, 1)
            channels.focusEditor(channel)
        else:
            unavailable("No supported instrument plugin is selected")
    elif cc == 107:
        unavailable("Close all plugins is not available in the MIDI API")
    elif cc == 108:
        unavailable("Zoom to fit is not available in the MIDI API")
    elif cc == 109:
        activate_workspace(last_workspace if last_workspace is not None else inferred_workspace())
        unavailable("Workspace restored; plugin windows cannot be closed by the MIDI API")
    elif cc == 110:
        general.undoUp()
    elif cc == 111:
        general.undoDown()
    elif cc == 112:
        global_command(midi.FPT_Save, event)
    elif cc == 113:
        global_command(midi.FPT_F8, event)
    elif cc == 114:
        global_command(midi.FPT_F4, event)
    elif cc == 115:
        if general.getVersion() >= 25:
            patterns.clonePattern(patterns.patternNumber())
        else:
            unavailable("Pattern cloning requires MIDI API version 25")
    elif cc == 116:
        navigate_pattern(-1)
    elif cc == 117:
        navigate_pattern(1)


def last_track():
    # trackCount includes the special Current track, which is not an insert.
    return mixer.trackCount() - 2


def show_frame(scroll=False):
    ui.miDisplayRect(frame_start, frame_start + FRAME_SIZE - 1, midi.MaxInt)
    if scroll:
        ui.scrollWindow(0, frame_start + FRAME_SIZE - 1)
        ui.scrollWindow(0, frame_start)


def hide_frame():
    ui.miDisplayRect(frame_start, frame_start + FRAME_SIZE - 1, 0)


def OnInit():
    global rack_view_state
    rack_view_state = (ui.getFocused(0), ui.getFocused(1), channels.channelCount())
    refresh_overlays(force=True)


def OnDeInit():
    hide_frame()
    hide_rack_frame()


def OnProjectLoad(status):
    global frame_start, rack_start, rack_view_state
    frame_start = min(frame_start, max(1, last_track() - FRAME_SIZE + 1))
    rack_start = 0
    rack_view_state = (ui.getFocused(0), ui.getFocused(1), channels.channelCount())
    pressed_buttons.clear()
    pressed_shortcuts.clear()
    refresh_overlays(force=True)


def show_rack_frame(scroll=False):
    count = min(FRAME_SIZE, channels.channelCount() - rack_start)
    if count > 0:
        flags = midi.CR_HighlightChannelName
        if scroll:
            flags |= midi.CR_ScrollToView
        ui.crDisplayRect(0, rack_start, 0, count, midi.MaxInt, flags)
    else:
        hide_rack_frame()


def hide_rack_frame():
    ui.crDisplayRect(0, 0, 0, 1, 0, midi.CR_HighlightChannelName)


def refresh_overlays(force=False):
    global last_overlay_refresh
    now = time.monotonic()
    if (
        force
        or last_overlay_refresh is None
        or now - last_overlay_refresh >= OVERLAY_REFRESH_SECONDS
    ):
        if ui.getFocused(0):
            show_frame()
        else:
            hide_frame()
        if ui.getFocused(1):
            show_rack_frame()
        else:
            hide_rack_frame()
        last_overlay_refresh = now


def OnIdle():
    global rack_start, rack_view_state
    count = channels.channelCount()
    state = (ui.getFocused(0), ui.getFocused(1), count)
    state_changed = state != rack_view_state
    if state_changed:
        rack_view_state = state
        rack_start = min(rack_start, max(0, count - FRAME_SIZE))
    refresh_overlays(force=state_changed)


def handle_rack_message(event):
    global rack_start

    cc = event.data1
    value = event.data2
    count = channels.channelCount()
    rack_start = min(rack_start, max(0, count - FRAME_SIZE))

    if cc == BANK_CC:
        event.handled = True
        delta = value - 64
        if delta:
            rack_start = max(0, min(max(0, count - FRAME_SIZE),
                                    rack_start + 2 * delta))
            show_rack_frame(scroll=True)
    elif cc in PAN_CCS:
        event.handled = True
        channel = rack_start + PAN_CCS.index(cc)
        if channel < count:
            pan = channels.getChannelPan(channel) + (value - 64) / 64
            channels.setChannelPan(channel, max(-1.0, min(1.0, pan)))
    elif cc in FADER_CCS:
        event.handled = True
        channel = rack_start + FADER_CCS.index(cc)
        if channel < count:
            channels.setChannelVolume(channel, value / 127, midi.PIM_AlwaysPickup)
    elif cc in MUTE_CCS or cc in SOLO_CCS or cc in ARM_CCS:
        event.handled = True
        if value != 0 and cc not in pressed_buttons:
            pressed_buttons.add(cc)
            if cc in MUTE_CCS:
                channel = rack_start + MUTE_CCS.index(cc)
                action = channels.muteChannel
            elif cc in SOLO_CCS:
                channel = rack_start + SOLO_CCS.index(cc)
                action = channels.soloChannel
            else:
                channel = rack_start + ARM_CCS.index(cc)
                action = channels.selectOneChannel
            if channel < count:
                action(channel)


def OnMidiMsg(event):
    global frame_start

    if event.status == SHORTCUT_CHANNEL_STATUS and event.data1 in SHORTCUT_CCS:
        event.handled = True
        cc = event.data1
        if cc == 105:
            if ui.getVisible(4):
                ui.hideWindow(4)
            else:
                ui.showWindow(4)
        elif event.data2 == 0:
            pressed_shortcuts.discard(cc)
        elif event.data2 == 127 and cc not in pressed_shortcuts:
            pressed_shortcuts.add(cc)
            handle_shortcut(cc, event)
        return

    if event.status != MIDI_CHANNEL_STATUS:
        return

    cc = event.data1
    value = event.data2
    if value == 0 and (cc in MUTE_CCS or cc in SOLO_CCS or cc in ARM_CCS):
        pressed_buttons.discard(cc)
    if ui.getFocused(1):
        handle_rack_message(event)
        return
    if not ui.getFocused(0):
        return

    if cc == BANK_CC:
        event.handled = True
        delta = value - 64
        if delta:
            frame_start = max(1, min(last_track() - FRAME_SIZE + 1,
                                     frame_start + 2 * delta))
            show_frame(scroll=True)
    elif cc == STEREO_CC:
        event.handled = True
        track = mixer.trackNumber()
        if 0 <= track <= last_track():
            stereo = mixer.getTrackStereoSep(track) + (value - 64) / 64
            mixer.setTrackStereoSep(track, max(-1.0, min(1.0, stereo)))
    elif cc in PAN_CCS:
        event.handled = True
        track = frame_start + PAN_CCS.index(cc)
        pan = mixer.getTrackPan(track) + (value - 64) / 64
        mixer.setTrackPan(track, max(-1.0, min(1.0, pan)))
    elif cc in FADER_CCS:
        event.handled = True
        track = frame_start + FADER_CCS.index(cc)
        mixer.setTrackVolume(track, value / 127, midi.PIM_AlwaysPickup)
    elif cc in MUTE_CCS or cc in SOLO_CCS or cc in ARM_CCS:
        event.handled = True
        if value != 0 and cc not in pressed_buttons:
            pressed_buttons.add(cc)
            if cc in MUTE_CCS:
                mixer.muteTrack(frame_start + MUTE_CCS.index(cc))
            elif cc in SOLO_CCS:
                mixer.soloTrack(frame_start + SOLO_CCS.index(cc))
            else:
                mixer.armTrack(frame_start + ARM_CCS.index(cc))
