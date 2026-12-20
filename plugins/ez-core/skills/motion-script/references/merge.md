# Merge the runs into one motion script

Below are a video's measured motion events (OpenCV, between consecutive frames) and the lines that a describer wrote for each short run of its frames. Each describer line is `<start>-<end> | <element> | <motion> | <evidence>`; runs overlap by one frame, and a motion that crosses a run's end shows in both runs. Write the video's motion script from them.

1. Join the lines of one element doing one motion across neighbouring runs into one line, from the first start to the last end. Two lines name one element when they describe the same thing in the same place (`text "Sale"` and `title "Sale"` in one place are one element: keep the fuller name).
2. A measured event decides the kind, direction and timing of a whole-picture motion (zoom, the picture moving, a fade, a cut): where a describer line disagrees with it, the event wins. A describer line that names no measured event (text typing in, a colour change) stays as the describer wrote it. A line that has the whole picture, the background or the page zoom, move or fade where no measured event of that kind overlaps it is left out: what changed there is an element, and another line names it. Where the describers name what moves on a plain background (a text block, a browser window), that name stays: `whole picture` or `background` takes its place only when no describer named the content.
3. Leave out `still` lines, a line only one describer wrote that a neighbouring run contradicts, and `unread` lines (name each unread frame in one line after the script instead).
4. Keep a separate line for each element: the background zooming while a title slides in are two lines.
5. Keep the describers' speed words (`slowly`, `quickly`) and their way of naming a motion (`zooming in`, `sliding in from the left`, `swipe to the right`, `fading out`).

Answer with only the script, no heading and no other text, one line per motion, ordered by start time, then by element:

```text
<m:ss.s>-<m:ss.s>  <element> <motion>
```

For example:

```text
0:00.0-0:04.0  background image slowly zooming in
0:00.5-0:01.5  text "Summer sale" sliding in from the left
0:04.0-0:04.5  background image swipe to the right
0:05.0-0:06.0  text "Summer sale" fading out
```
