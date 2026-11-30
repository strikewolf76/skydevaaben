# TempoPAD C16 MK2 FL Studio workflow

## PAD bank B

Physical layout, top to bottom and left to right. These suggested colors use
the on-device palette listed on page 18 of the [MK2 manual](Tempopad%20C16%20MK2.pdf).

| Row | Column | CC | Action | Suggested color |
| --- | --- | --- | --- | --- |
| 1 | 1 | 110 | Undo | Orange |
| 1 | 2 | 111 | Redo | Cyan |
| 1 | 3 | 112 | Save project | Wine Red |
| 1 | 4 | 113 | Plugin Picker | Indigo Purple |
| 2 | 1 | 114 | New empty pattern | Green |
| 2 | 2 | 115 | Clone current pattern | Light Green |
| 2 | 3 | 116 | Previous existing pattern | Chartreuse |
| 2 | 4 | 117 | Next existing pattern | Chartreuse |
| 3 | 1 | 106 | Open selected instrument | Light Blue |
| 3 | 2 | 107 | Close all plugins **(unavailable)** | Red |
| 3 | 3 | 108 | Zoom fit **(unavailable)** | Yellow |
| 3 | 4 | 109 | Restore workspace **(partial)** | Light Red |
| 4 | 1 | 102 | Produce: Channel Rack + Mixer | Cyan |
| 4 | 2 | 103 | Compose: Piano Roll | Blue |
| 4 | 3 | 104 | Arrange: Playlist | Purple |
| 4 | 4 | 105 | Toggle Browser | Orange |

Set all pads to CC on **MIDI channel 16** in PAD bank B. Use momentary mode
with press 127 and release 0 for every pad except Browser. Set Browser to
toggle mode, alternating 127 and 0. Its handler assumes exactly one CC message
per physical press; both values toggle the current Browser state.

Configure pad messages and colors on the hardware or in its editor; the script
does not control LEDs. In Custom mode colors indicate triggering; hold MODE to
enter Dark mode for continuously lit pads that turn off when triggered (manual
page 19). Other banks or devices sending the same CCs on channel 16 will also
trigger these actions: MIDI does not identify a pad bank.

## Install

Copy [device_TempoPAD_C16_MK2_Mixer.py](device_TempoPAD_C16_MK2_Mixer.py)
into a dedicated folder under the FL Studio user data folder's
`Settings/Hardware`. Restart FL Studio and select **Synido TempoPAD C16 MK2
Mixer (user)** for the enabled input in MIDI Settings. After subsequent edits,
use **View > Script output > Reload**. Return focus to the appropriate FL
window after closing Script output; the existing mixer and rack controls depend
on focus. Keep the existing CTRL bank B channel-1 mappings and MMC configuration
described in the [setup plan](../setup-plan.md).

## Behavior and limitations

- The Mixer and Channel Rack mapping frames are refreshed periodically so they
  remain visible while the script is enabled and their windows are open.
- Only the frame for the focused Mixer or Channel Rack remains visible; the
  other view's frame is cleared when focus changes.
- CC 102 shows both the Channel Rack and Mixer, focuses them in sequence, and
  alternates which one receives focus last on each press.
- Produce, Compose and Arrange show their listed windows, hide the other main
  workspace windows, and focus Mixer, Piano Roll or Playlist respectively.
  Browser visibility is independent. CLEAN restores the last explicitly chosen
  workspace, or infers one from focus/visibility and otherwise uses Arrange.
- The [official MIDI API](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/midi_scripting.htm)
  documents closing individual channel editors but not closing *all* instrument
  and mixer effect windows without affecting other windows. CLOSE FX is a
  notified no-op; workspace changes and CLEAN do **not** close plugin windows.
  Use FL Studio's **View > Close all plugin windows** instead.
- ZOOM FIT is a notified no-op: the documented API provides incremental zoom,
  not a selection/arrangement fit command.
- Undo and redo use `general.undoUp()` and `general.undoDown()`, not the
  legacy `general.undo()` toggle. Save, Plugin Picker and New use the native
  `FPT_Save`, `FPT_F8` and `FPT_F4` transport commands. New invokes FL
  Studio's next-empty-pattern command and naming dialog.
- Clone calls `patterns.clonePattern()` with the active pattern index. The
  official reference does not guarantee selection of the resulting clone;
  verify the result in FL Studio. Native cloning may close the Piano Roll.
- Previous/Next enumerate patterns across the default and custom groups and do
  not wrap. Pattern group enumeration requires MIDI API version 28; cloning
  requires version 25. On older APIs these actions report an unavailable hint.
- The pre-existing script uses API version 14 features. No FL Studio release
  range has been verified for this expanded script; check `general.getVersion()`
  in the FL Script output interpreter. API version 28 or later is needed for
  all currently implemented actions. Limitations above apply at every version.

## Manual verification

The bank, including Save, Plugin Picker and New, has been tested on the
TempoPAD in FL Studio. Back up the project before further testing.

- Check CC/channel/mode and colors for all 16 pads, including Browser sending
  exactly one alternating-value message per press.
- Try Undo/Redo, Save on a named and an unsaved project, Plugin Picker, New,
  and Clone; confirm clone selection and contents.
- Test Previous/Next with gaps, groups, and first/last patterns.
- Test instrument focus, all workspace buttons, CLEAN, and Browser while
  playback is running; confirm plugin windows remain open as documented.
- Check the existing CTRL bank B mixer and Channel Rack controls, red frame,
  unused MIDI, and MMC transport. Confirm windows retain their positions.
