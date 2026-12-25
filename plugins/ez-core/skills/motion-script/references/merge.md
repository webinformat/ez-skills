# Merge the runs into one motion script

Below are a video's measured motion events (OpenCV, between consecutive frames) and the lines that a describer wrote for each short run of its frames. Each describer motion line is `<start>-<end> | <element> | <motion> | <evidence>`; runs overlap by one frame, and a motion that crosses a run's end shows in both runs. A run may also have `gist:` lines (what happens in the run) and `text:` lines (the words shown on screen, also text that never moves). Write the video's motion script from the motion lines, then a short summary of the video from the `gist:` and `text:` lines.

1. Join the lines of one element doing one motion across neighbouring runs into one line, from the first start to the last end. Two lines name one element when they describe the same thing in the same place (`text "Sale"` and `title "Sale"` in one place are one element: keep the fuller name).
2. A measured event decides the kind, direction and timing of a whole-picture motion (zoom, the picture moving, a fade, a cut): where a describer line disagrees with it, the event wins. A describer line that names no measured event (text typing in, a colour change) stays as the describer wrote it. A line that has the whole picture, the background or the page zoom, move or fade where no measured event of that kind overlaps it is left out: what changed there is an element, and another line names it. Where the describers name what moves on a plain background (a text block, a browser window), that name stays: `whole picture` or `background` takes its place only when no describer named the content.
3. `gist:` and `text:` lines are not motion lines: they never go in the script. Leave out `still` lines, a line only one describer wrote that a neighbouring run contradicts, and `unread` lines (name each unread frame instead, in a line of its own, `Unread: <m:ss.s> <file>`, right after the script and before the `=== SUMMARY ===` line).
4. Keep a separate line for each element: the background zooming while a title slides in are two lines.
5. Keep the describers' speed words (`slowly`, `quickly`) and their way of naming a motion (`zooming in`, `sliding in from the left`, `swipe to the right`, `fading out`).

Summary: 3 to 5 plain sentences, or a few short bullets, saying what happens in the video as a viewer would tell it: who or what is in it, what they do, in what order and roughly when (seconds). Build it from the `gist:` lines, joining runs that say the same thing. It must name every piece of on-screen text from the `text:` lines, quoted, including text that stays on screen the whole time or most of it (say so: "a caption … stays on screen"); the same text in neighbouring runs is one piece, with small differences between runs settled to the fullest reading. No motion terms (zoom, pan, fade), no measurements, nothing the lines do not say.

Answer with only the script, then a line holding exactly `=== SUMMARY ===`, then the summary, no heading and no other text. The script is one line per motion, ordered by start time, then by element:

```text
<m:ss.s>-<m:ss.s>  <element> <motion>
```

For example:

```text
0:00.0-0:04.0  background image slowly zooming in
0:00.5-0:01.5  text "Summer sale" sliding in from the left
0:04.0-0:04.5  background image swipe to the right
0:05.0-0:06.0  text "Summer sale" fading out
=== SUMMARY ===
A beach scene opens the video and a title "Summer sale" slides in at 0:00.5, then the view swipes to a second shot at 0:04. A caption "Up to 50% off" stays on screen the whole time.
```
