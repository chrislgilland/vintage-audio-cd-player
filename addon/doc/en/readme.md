# Vintage Audio CD Player

By Chris Gilland.

Welcome to the Vintage Audio CD Player, a small add-on that turns
your computer's CD drive into a simple, friendly audio CD player.
Put in an audio CD, press Play, and enjoy your music. That is the
whole idea. The player does not rip CDs and it does not burn CDs.
It only plays them, the way the portable CD players of the late
1980s and early 1990s did, and it looks the part: a big clamshell
lid that fills your screen, a clear round window in the lid where
you can watch the disc spin while it plays, and an LCD-style
display that shows the track number and the time.

Everything the player needs is built into the add-on itself. Its
own playback engine does the work, so no other player program
opens, and nothing extra runs in the background.

## Getting started

The player opens and closes with one key: NVDA, Windows,
Semicolon. Press it and the player appears, filling the screen.
Press it again and the player goes away. If a CD is playing when
you close the player, it keeps right on playing; closing the
window only hides it. The Close button and the window's close X
hide it in exactly the same way.

The shortcut is an ordinary NVDA gesture. You will find it in
NVDA's Input Gestures dialog, under Vintage Audio CD Player,
where you can change it to a different key if you ever want to.
With NVDA's input help on (NVDA, 1), pressing the key tells you
what it does instead of doing it.

There is nothing to set up before your first disc. If a disc is
already in the drive when you open the player, the player finds
it. If the drive is empty, put a disc in and the player notices
on its own; there is no need to close and reopen anything.

## Playing a disc

When a disc is in the drive, the player's display names it, the
track list fills with its tracks, and you are ready to listen.
Press Play (Alt, P) and the first track begins. While music is
playing, the Play button becomes a Pause button; press it again
to pause, and once more to carry on where you left off.

The track list is the heart of the player. Press Alt, T to go to
it, arrow up and down through the tracks, and press Enter on the
one you want. Enter always starts that track playing: from a
stop, from a pause, or straight from another track that is
already playing.

Next Track (Alt, N) and Previous Track (Alt, B) move through the
disc. Previous Track behaves the way it does on a real CD
player: pressed more than a few seconds into a track, it starts
that track over; pressed near the beginning, it takes you to the
track before. Rewind (Alt, R) jumps back ten seconds and Fast
Forward (Alt, F) jumps ahead ten seconds, so you can find a
moment inside a long track.

Stop (Alt, S) stops the music and puts everything back to a
clean start. It switches Repeat and Play Mode off, forgets where
you were, and cues up the first track, so the next time you press
Play the disc starts from the beginning, unless you first choose
a track in the track list.

Eject (Alt, J) stops the music and ejects the disc. You can also
eject the disc yourself at any time: if a disc leaves the drive
while it is playing, the player stops and goes back to showing
that there is no disc, and when you put a new disc in, it appears
by itself, just as the first one did.

## The controls and their keys

Tab and Shift, Tab move you through the player's controls, and
Enter or Space works the control you are on. While the player
window is in front, every control also has an Alt key of its own:

* Previous Track: Alt, B
* Rewind (back 10 seconds): Alt, R
* Play / Pause: Alt, P
* Stop: Alt, S
* Fast Forward (forward 10 seconds): Alt, F
* Next Track: Alt, N
* Eject: Alt, J
* Repeat: Alt, E
* Play Mode: Alt, D
* Track List: Alt, T
* Volume: Alt, V
* Mute: Alt, M
* Settings: no Alt key; Tab to it and press Enter
* Close: Alt, C

## Volume and mute

The Volume slider (Alt, V) is a vertical slider. With it in
focus, Up Arrow makes the player louder and Down Arrow makes it
quieter, and NVDA announces the volume as a percentage as you
move it. Mute (Alt, M) silences the player without stopping the
disc: the music keeps playing silently, and when you press Mute
again, the sound comes back at exactly the volume you had
before. The player's volume and mute are its own. They never
touch the Windows volume, and they never touch NVDA's voice.

## Repeat and Play Mode

Repeat (Alt, E) cycles through three settings, and the player
says each one as you choose it: Repeat off, which is the
default, then Repeat One, which plays the current track over
and over, then Repeat All, which starts the disc again when it
finishes, and then back to off.

Play Mode (Alt, D) also cycles through three settings, and it
too speaks each one: Off, the default; Shuffle; and Intro Scan.
In Shuffle, the player plays every track on the disc once, in a
random order, then stops and returns Play Mode to Off. Intro
Scan plays the first fifteen seconds of each track and moves
on; when it has sampled the last track it stops and returns
Play Mode to Off. If you press Next or Previous during Intro
Scan, the player moves to that track, plays it in full, and
turns Play Mode off. Changing either Repeat or Play Mode in the
middle of a track never restarts the track; it simply takes
effect from there. And remember that Stop turns both of them
off, ready for a fresh start.

## Track titles

When you put a disc in, the player quietly tries to find the
names of its tracks. It looks in three places, in this order:
the gnudb CD database on the internet; MusicBrainz, also on the
internet; and finally the CD-Text that some discs carry on the
disc itself. The first place that knows the disc wins.

If no titles can be found, the player says nothing about it. The
track list simply shows Track 1, Track 2, and so on, with the
length of each track, and the music plays exactly the same.
Titles the player finds on the internet are remembered on your
computer, so the same disc will not need the internet the next
time you play it. The only information ever sent is the disc's
own identification and its track lengths; nothing about you
leaves your computer.

## Settings

The Settings button opens the player's settings, in a small
dialog of their own. Nothing changes while you are looking:
press Escape, or Cancel, and everything stays as it was; press
OK and your choices take effect and are remembered.

The Drive setting chooses which CD drive the player uses, for
computers that have more than one. With a single drive there is
a single entry, and if no drive is found the list is simply
empty. Changing the drive while a disc is playing stops the
music and loads the new drive.

Automatically look up track titles from the CD databases is
checked by default. Uncheck it and the player makes no internet
lookups at all. Titles stored on the disc itself, in CD-Text,
are still read either way.

The Theme setting chooses the colour of the whole player shell.
Black is the default. The full list is Black, Fire Engine Red,
Light Charcoal Gray, Snow White, Fluorescent Bright Neon
Yellow, Fluorescent Bright Neon Green, Fluorescent Bright Neon
Blue, Turquoise, Dark Burgundy, Brown, Beige, Hot Pink, Baby
Pink, Baby Blue, Baby Purple, Bright Fluorescent Neon Purple,
and Rainbow, which covers the shell in blotches of red, orange,
yellow, green, blue, indigo, and violet. Whichever theme you
choose, the buttons always stay clearly noticeable against the
shell, and the change is not subtle: the whole player changes
colour at once.

## Closing the player

Closing the player never stops the music. Press NVDA, Windows,
Semicolon, use the Close button (Alt, C), or click the window's
close X, and the player hides; a playing CD plays on. Bring the
player back with the same shortcut whenever you want to pause,
stop, or change anything. Playback truly ends only when you
press Stop, Pause, or Eject, when the disc is removed, or when
NVDA itself closes or the add-on is disabled.

Thank you for listening with the Vintage Audio CD Player.
