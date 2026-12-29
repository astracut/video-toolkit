**Learn how it is made; do not copy its idea, its colors or its words. A film with a coin that jumps into a word is this one.**

# Pindle: a 27.5 s product film where each thing becomes the next thing

An invented invoicing app. 1920x1080, 60 fps. Built only from edit scripts.
**Little room? Read section 1, the table in 2, then only the recipe for the join you are making, then section 5.**

To build it in the chat: send 00 to 09 one after the other through `edit`, each as one call, on an empty project of
1920x1080, 60 fps. Needed: the mod `studio.astracut.motif` (card) and the font Inter ExtraBold. Without the mod use
`shape rect` with `radius=`; then what grows has to grow by `scale`.

## 1. How the idea was found (do this first, on paper)

1. Take the logo apart into one or two plain shapes. Here a p = one COIN (disc) + one BAR (pill).
2. List what each shape can BE in this product. Coin: full stop, currency sign, seal, bowl of a letter, switch, send
   button, dot of the i. Bar: edge of the coin, paper, stem, caret, pill, chart bar.
3. Find two-word lines for what the user does, and look for a word that hides in the next one: Send is inside Spend, and
   the missing letter is the logo. To find such pairs, add or take away one letter of each verb (mail/email, bill/build,
   plan/plane, pack/package), or see which letter looks like your shape (o, i, p, l, t).
4. Chain: the last picture of a scene must already hold the first thing of the next. Write "X becomes Y" for each join.
   If a join has no such sentence, change the scene, not the transition.
5. Give the shape one meaning and keep it. Here: coin left = owed, coin right = paid, in the wall and in the product.
6. For every move ask "what pushes it?" The coin writes a line, is carried by a fold, is pressed by a flap, rolls. It JUMPS
   only twice, where the jump is the event (Send > Spend, and onto the i). One answer for everything is a habit, not an idea.

The same steps for another product, so that you do not copy coins and invoices: a parcel app, logo = a square with a
line across it (a box with its tape). Square: parcel, door, window, map tile, app window. Line: tape, road, scan line,
shelf. "Pack it." the tape closes the square. "Track it." only the first letters change, "ack it." stays, and the tape
runs on as a road. One parcel becomes a wall of parcels; one of them opens and is the app; its lid closes and is the logo.

## 2. Idea table

| # | seconds | line | what the picture does | what becomes what |
|---|---|---|---|---|
| 1 | 0-2.1 | (mark) | the coin nearly fills the picture, turns, and seen from the side it is a bar | edge of the coin -> bar; both -> p |
| 2 | 2.1-6.1 | Bill it. | the bar opens into a sheet, the coin rolls over it and leaves the line behind; the sheet folds down into an invoice | bar -> paper; coin -> pen -> full stop -> currency sign |
| 3 | 6.1-10.9 | Send it. | the invoice folds up and carries the coin; sealed, it flies past Mon, Tue, Wed and comes at us | invoice -> envelope; coin -> seal; envelope -> next ground |
| 4 | 10.9-13.25 | Spend it. | the full stop jumps into the word, which makes room and gives way under it | full stop -> p (the logo); Send -> Spend, all else stays |
| 5 | 13.25-15.4 | Spend it. | the ground closes to a pill in a wall of clients; coins cross in a wave, owed turns to paid | ground -> pill; one -> many; logo lying down -> switch |
| 6 | 15.4-18.3 | Bill Mara 900 | the wall goes dark, the one blank pill comes near; the full stop of "Send it." rolls into it | one of many -> prompt; full stop -> send button; bar -> caret |
| 7 | 18.3-20 | (window) | the press opens the prompt; its parts and pills of the wall go to their places one after the other | prompt -> window; its line -> first invoice; button -> coin of that invoice; caret -> chart; "Bill it." -> picture |
| 8 | 20-23.2 | Bill > Send > Spend | the picture swaps its verb twice; when it says Spend, Mara has paid: row, total, bar | the film -> a picture in the product -> the full frame |
| 9 | 23.2-27.5 | pindle | the stem of the p swells until it is the light ground; the full stop jumps onto the i; a small coin writes the three lines; 1.5 s of rest | stem -> ground; Spend -> pindle; full stop -> dot of the i |

Which join stands in which file (change both, or the join breaks): B 01+02 · C 02+03 · D 03+04 · F 04 (sheet)+05 · I 05+06 ·
J 05 (Juno, Otto), 06 (caret, button), 07, 08 (picture, chart) · L 08+09.

## 3. Sizes, places, times: read this before you copy a number

- **Units.** `x=70px` on a clip, group or text = pixels from the middle. A bare `x=0.2` there is a share from -1 to 1. Inside a
  mod (`filter "...card" x=-135`) numbers are always bare pixels. `x=-507` on a text would put it far outside the picture.
- **Size on the screen** = drawn px x scale (x scale of its group) / (1 - z/4.5 - camera z). z is the depth of the thing.
  Example, end of 08: picture scale 0.5, z 0.045, camera z 0.505: 0.5 / (1 - 0.01 - 0.505) = 1.03. It fills the frame with 3 %
  to spare. For things near z 0 leave z/4.5 out. When in doubt: raise camera z in `see` until no edge is left.
- The same coin is drawn in two ways: a group 1000 px wide shown with scale=0.101, or a card with width=101. Both are 101 px.
- A group of 1920x1080 shown with scale 0.5 at x=3840: a part at x=-374 inside is at 3840 - 374 x 0.5 = 3653 in the world.
- **Times inside a group are the group's own.** Write all `anim` lines before the `group` line and use film seconds. To
  change something in a finished group: `look GROUP` shows its parts with their own times; subtract the group's start.
- **Cutting a line into pieces.** `w = split LINE "S|end it"` does it exactly. By hand, in an older editor: (1) Put the whole line in and `see "T" exact size=1080`. (2) Note the left edge of each
  piece in px from the middle. (3) Put each piece in alone at x=0 and note its left edge. (4) x of the piece = edge in the
  whole line - edge alone. Example, size 210: "Mara 900" starts at -251 in "Bill Mara 900" and at -386 alone: x = +135.
  Another size of the same line: multiply. (5) Compare one frame before and one after the change, then delete the whole line.
- **Pivot of a fold.** Group: share of the PICTURE height, a fold 300 px under the middle = 300/1080 = `pivot_y=0.2778`, above
  the middle `-0.2778`. A shape of its own: share of the SHAPE, its upper edge = `pivot_y=-0.5`, whatever its height is.
  Signs of pitch used here: a sheet hanging from its upper edge folds up towards the eye with `0>-90`, a sheet standing on
  its lower edge folds down towards the eye with `0>90`.
- **Names.** Every name begins with its scene and is used once. On the command line a name from an earlier script is refused
  (tested); `help` says that in the chat later scripts know it (not tested). These scripts never need an old name: a role goes
  on by a new clip, see A. So a move of an old clip is written in the script that made it; its comment says JOIN.
- **Leave ease= out.** Written only where two things must run exactly together (coin and cover, the two halves of a fold), in
  the jump, for a step (typing) and for slow drifts (`soft`).

## 4. Recipes

**A. The hand-over (under every join).** Old clip and new clip show the same picture: same size, place, colour, light. The old
one ends at T, the new one starts at T, both at rest or both under the same camera move. No fade. Then
`see "T-0.017,T,T+0.017" exact`: if you can tell which is which, a number is wrong.

**B. A coin is a bar, a bar is a sheet (01, 02).** A `rim` card, 16 wide, as TALL as the coin, darker orange, starts when the coin
is a thin line (yaw near 90). It widens to 120 while an ink card opens inside it. Then the bar moves out from behind. Give height
and y in one `anim` (y = half of what the height grows), so the top edge stands still. The sheet: a card that starts with exactly
the bar's size, radius and place, `width=120>1240 height=560>600 radius=60>0`. Turn the coin from 180 to 0: at 180 its light is
mirrored.

**C. Fold (02, 03).** Each part is a clip with its pivot on the fold. Front `pitch=0>-88 ease=in-sine`, then its back, another
clip, `pitch=-92>-180 ease=out-sine`, starting at that very time. Between 88 and 92 degrees anything may change (at exactly 90 the frame is empty): a rectangle becomes the
triangle of the flap. Let the paper move the coin: the coin starts when the free edge reaches it and ends on the fold.
For a turn in free space (envelope, yaw) add an edge: a bar for the ONE frame where the sheet is a line, 25 % taller than the
sheet, because the near edge of a turned sheet looks taller.

**D. A thing becomes the next ground (03, 04).** Its paper has the colour of the next ground. It grows until it covers the
picture, and its line grows with it to the size it has in the next scene (375 x 1.2 = 450). Both at the same z. Let a roll and a yaw
of the camera end LATER than the growth (11.6 against 10.85): the arrival lives on in the next scene. Look for light
corners just before the change; if there are any, less roll.

**E. The coin writes a line (02, 09).** The finished line lies under a cover card in the colour of its ground. The left edge of the
cover is always under the coin: x - width/2 = x of the coin, at the start and at the end. Same times, same ease on both.

**F. The verb is swapped, the rest stays (04).** Cut the line only where it opens: "S" and "end it". The jump: x and size are ONE leg,
the height has two:
```
anim s4_coin 11.35>12.2 x=4005px>3026px scale=0.101>0.214 ease=inout-sine
anim s4_coin 11.35>11.77 y=684px>180px ease=out-quad
anim s4_coin 11.77>12.2 y=180px>637px ease=in-quad
```
Never `x=a>b>c y=a>b>c` in one line: the coin stops dead at the top. The letters make room while it is in the air.
**The landing needs an answer within 3 frames,** or the coin is a bullet: coin `height=1>0.88>1 width=1>1.08>1` with y down by half of
what it lost, neighbours down 13 px and back in 0.3 s. Then the stem: it moves out first and grows 0.06 s later. The new full
stop rolls out from behind the t (z -0.001, so under the letter).
A second way, for the small picture (08): the old verb turns `pitch 0>-90`, the new one `90>0`, while "it." makes room.

**G. One becomes many (04, 05).** Build the wall at its final places BEHIND the sheet, before the sheet closes. Then only two things
move: the sheet shrinks and the camera steps back. The sheet is a pill from the start: radius = half the height, and so large
that its round ends lie outside the picture (2850x1620). No radius key, never a box. Its neighbours need another colour.
Step back until most pills are whole; shift every second row by half a pill.

**H. A wave and labels without keys (05).** One pill has its keys. `dup coin 12.42` starts 0.12 s later than the first (12.3), so its
coin crosses 0.12 s later (the start time shifts all keys). "owed" and "paid" lie under the two places of the coin: it covers one
and uncovers the other. The light is a card that grows with the coin: `width=320>1880 x=-710>0` beside `x=-710>710`, same times.

**I. One of the many becomes the prompt (05, 06).** It was in the wall from the start: blank, another colour, with a caret. It steps
forward in z (-0.04 > 0.03), then a dark veil fades in at z 0.02, and the camera goes to it. Its button comes from the wall too.
Typing: one text, `in=Typewriter:0.866`, 13 letters = one every 4 frames. The caret has one key per letter with `ease=[1,0,1,0]`,
which holds a value until the next key. A caret on a straight line runs away from the letters, because they are not equally wide.
Pointer: only when the line has been readable for 0.2 s.

**J. Pieces assemble into the product (05-08).** Ask of each part: where was it in the last picture? Write a list with one start
time per part, at least 0.15 s apart for things that fly in, and one path per part that crosses no other: Mara goes right,
the caret falls straight down, the picture comes from the upper left, Juno and Otto from the right. A coin is one coin: the
button rolls away, it is not copied. A clip of the wall lights up when its z passes the veil. No copies in front of old
pills: at another depth they do not cover each other and everything stands double.

**K. One cause, then a chain (08).** Picture 21.27 > coin of the row 21.3-21.75 > total 21.76-22.2 > bar 22.15-22.5. The bars and
the other rows stand still in that time; in the picture only the stem and the new full stop finish the p. In the total only the
figures that change turn over.

**L. The film in the window, and back to the full frame (08, 09).** The picture is a group of 1920x1080 at scale 0.5. Camera to its
middle, z 0.505 (formula in 3), with a roll that is still ending when the next thing starts. Scene 9 is a group at the same
place, scale and z, with the same parts; it may start before the camera rests.

**M. Back to the logo (09).** The stem has the colour of the light ground. `width=78>3500 height=363>3500` with a constant
radius=1750: a pill, then a circle, never a box. Letters of the same colour drown in it. "ındle" with a dotless i; the full stop
jumps onto it. Finish the name, then leave it alone: nothing may break the logo again. Rest 1.2 s or more, the camera still
coming nearer very slowly.

## 5. Traps in the edit language, and what works

Size and shape
- `anim SHAPE width=..>..` on a native shape or a group is a stretch factor (1 = as drawn), not px. Good for a squash. Grow
  things with the card: px, round corners.
- Mod colours are lists from 0 to 1. A `#hex` there gives white. They cannot be animated (`fill=[..]>[..]` is refused), nor can
  `color=` of a text: let a card in the other colour grow over or behind it.
- An animated `radius` lags behind width and height: a disc becomes a rounded square on the way. Leave radius constant and
  large; the card cuts it to a full round.
- A card that is a disc turns into a pill, not an ellipse, when only its height shrinks. For a true ellipse squash its group.
- `scale=0` is refused. Begin with 0.01. Groups and texts are pixels at size 1: draw large, show small.
- A group ends at 1920x1080. To cover more, draw it smaller and give the group scale 1.5.

Order and depth
- A mod directly on the timeline ignores the camera. Put it in a group, even alone.
- `above=1` on a mod means: directly above track 1, the lowest track, so BELOW all texts and shapes. Without it the mod lies
  over everything in its group. Several mods of the same kind lie in the order they were made.
- Between clips on the timeline z decides who is in front, also between groups. Keep one table for the film (here in 00).
  Sheets that meet at a fold need nearly the same z (0.001 apart), or the edges do not meet.
- On a null the depth of the null counts for the order, not that of the clip.
- Only clips, groups and texts can be copied with `dup`, not a mod. A copy of a group shares its inside: a new word in one
  is a new word in all. So keep the word outside the group.

Time and motion
- **`in=` is cut to half the life of its clip.** Typewriter:0.867 on a text of 1.6 s runs in 0.8 s and leaves the caret behind.
- A key outside the life of its clip is refused, and so is a name that is made further down in the script.
- There is no `ease=hold`; `ease=[1,0,1,0]` does it.
- `motion_blur=0.05` on small things that fly. Not on a group in which a card changes its size, and not on turning sheets:
  the old and the new edge stand side by side.

Warnings that `edit` and `look check` print. First look at each named second in steps of 2 frames, then decide.
- "far in too short a time" / "fast without motion blur" on folds, figures that turn over and the caret: left as they are here,
  after looking. On something that flies: give it blur or more time.
- "stops on its way" on the caret: meant, it is a step.
- "jolt" at a landing: do not wave it away. It is right only if something answers the landing (F).
- "words on top of other words": the mint letters under "ındle" have drowned in mint.

Looking
- A contact sheet shows weak scenes, not joins. Joins need steps of 1-3 frames, with `exact` (without it there is no blur).
- `see` takes 2 to 60 pictures at once. In a list of times it leaves out some that are one frame apart: read the times it
  answers, and ask again for a missing one.
- Frames to look at here: 0.78-1.0, 2.1, 6.5, 7.25, 7.8, 8.48-8.52, 10.85-10.9, 12.2-12.6, 13.5-13.7, 18.3-19.8, 23.2-23.7.

What is simplified on purpose: a real product window has more (menu, dates, buttons). Here it shows only what the film has told.
There is no sound.
