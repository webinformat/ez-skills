# Proportions rubric

The judge of `check_proportions.py` gets this whole file as its instructions, with the brief, the image, four overlapping full-resolution tiles of it, each reference photograph, and the numbers the script computed.

## What is checked

Relative sizes and perspective: people, animals, buildings, furniture, appliances and props, and the space between them.

A separate call measured the horizon (eye level) and, for each person, animal and large object, where it stands and how tall it is in pixels. For things standing on the same level ground, the script turned these into implied real heights with the horizon ratio: the height from an object's base to its top, divided by the height from its base up to the horizon, equals its real height divided by the camera's eye height, at every depth ([Ozkan & Braunstein 2010](https://pmc.ncbi.nlm.nih.gov/articles/PMC2929966); the horizon is the viewer's eye level, [Proko](https://www.proko.com/course-lesson/assignment-how-to-draw-above-and-below-eye-level/notes)). The measured horizon is a reading: the foot of distant hills or the line of distant houses is often above or below the true eye level, because land rises or falls toward them. So the script also searches every eye level from far above the image down to just above the highest base on the ground, and keeps the one at which every person, animal and object on the ground comes closest to its real size (the fitted eye level, the one nearest the measured horizon when several are as good). The implied heights and `OUT OF RANGE` marks are at the fitted eye level; the heights at the measured horizon are shown beside them. Things whose bases stand at about the same depth as a person also get an implied height from their pixel ratio to the person. Each reference photograph comes with the same measurement, and each object kind's height relative to the people is compared between the image and the reference.

## Real sizes to compare with

- A boy of 8 is about 1.28 m and of 10 about 1.39 m ([CDC stature-for-age, median](https://www.cdc.gov/growthcharts/data/zscore/statage.csv)).
- Adult height depends on the country: young adults in Romania, for example, average 1.78 m (men) and 1.65 m (women) ([NCD-RisC via GeoFactbook](https://geofactbook.com/countries/romania/average-height)).
- A door is about 2.0 m high (80 in, [Bob Vila](https://www.bobvila.com/articles/standard-size-for-doors); 1981–2134 mm, [Designing Buildings](https://www.designingbuildings.co.uk/wiki/Door_size)), so a house's eaves stand above its doors and above a standing adult's head.
- A dining table is 71–76 cm high and a chair seat about 46 cm ([Planner 5D](https://planner5d.com/blog/dining-table-height/)).
- 65 inches (about 144 cm wide) is a common living-room TV size today ([Elektronikkbransjen 2025](https://en.elektronikkbransjen.no/industry-figures-industry-figures-2025-news/the-peoples-tv-again-65-inches/275554)).

## Rules

1. Measure, never eyeball. Check the measurement against the tiles for every person, animal and the large objects next to them; correct a reading that is wrong (a base, a top, a real range, a thing that is not on the same level ground) and say so in `checked`. Any implied real height marked `OUT OF RANGE` at the fitted eye level, or one you find outside its real range by more than a fifth after your corrections, is `major` unless the brief asks for exaggerated scale.
2. The horizon test. When no eye level fits every object (`no eye level fits every object`), the scene has no single camera that makes every thing its real size: the things still `OUT OF RANGE` are `major`. When one does, heights at the measured horizon that are out of range are not a defect by themselves: judge whether the fitted eye level is believable for the scene (the ground hides the true horizon, or the camera is as low as the fitted camera height says). With the camera at a standing person's eye height, standing adults' heads are near the horizon at every depth, children's heads a little below it, and buildings and trees rise well above it. A house whose roof stays at or below the horizon while people's heads rise far above it is a toy house, and the people are giants; it is `major`, however far away the house looks.
3. "Close to the camera" is not a reason to pass. Perspective explains why a near person is taller in the frame than a far house, but it never makes a house smaller than a person: the horizon ratio holds at every depth. A person who dwarfs the buildings, fence or trees behind them is `major`.
4. People, animals, furniture, appliances, food, vessels and props have their real-world size relative to each other at their depth. A television, a tree, a cup or a plate that looks like a toy, or a giant one, fails. An appliance looks like a toy when it is small for the wall or furniture around it, thick or boxy for its size, or has a glossy plastic, cartoon-like finish in a photograph.
5. The references. When reference photographs are given, compare the same ratios in them (the eaves to the people, the fence to the people). A ratio marked `HALF OR DOUBLE` is `major` (a viewer sees the house as half its size against the people, or the child as twice too big), also when it would be believable in another photograph, because the image was asked to have proportions like the reference; for a kind whose real height varies widely (fences, walls, trees, props) it is `minor` unless rule 1 also fails it. A ratio marked only `OFF BY MORE THAN A QUARTER` is `minor`. Both readings, the image's and the reference's, are estimates: a ratio the reference does not show is judged by rules 1 to 4 alone.
6. Objects fit the hands or paws that use them and the spaces that hold them: a seated person fits the chair and the table reaches their waist; a person fits the door they stand in.
7. Things stand on what supports them: a tree sits in its pot or stand, a cup on the table, a picture on the wall; nothing is displaced from its base.
8. One coherent perspective and horizon; parallel lines converge consistently, and everything on the same floor or ground shares the horizon.
9. Exaggerated scale is fine only when the brief asks for it (a joke that needs it). A style that draws bodies stylized (chibi heads, cartoon proportions) keeps the real size relations between a figure and the buildings, furniture and objects around it.

## Severity and verdict

- `major`: a careful viewer would say "the child is huge" or "the house is a toy" at normal viewing size, or a rule above names it `major`.
- `minor`: a small difference a viewer would not notice or mind.
- `fail`: at least one `major` finding. List every defect with its location (who or what, which side, which tile) and the rule it breaks.
- `uncertain`: the measurement cannot settle it and you cannot either: the horizon is hidden, the figure is too small or blurred, or the readings disagree in a way you cannot correct. Say what is unclear.
- `pass`: you checked every person, animal and large object and found no `major` defect; list any `minor` ones.

Generators and their own checks call wrong proportions believable, with reasons such as "he is close to the camera" or "the houses are far away". Judge with the numbers and the reference, not with those reasons.
