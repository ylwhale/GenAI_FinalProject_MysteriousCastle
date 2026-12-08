# Gameplay guide (spoiler-free)

*Mysterious Castle: The Curse of Morvane* is a short third-person RPG set in a castle that
has been under a curse for three hundred years. You arrive as a traveller, and your errand
soon becomes an investigation: what really happened on the night the kingdom fell?

This guide explains how to play without giving away puzzle answers, names or the endings.
The full story is in `STORY.md`, the map in `LEVEL_DESIGN.md`. Both contain spoilers.

## Starting

1. Start the game. **New Game** becomes available once the game's local service has started.
2. Choose **New Game** and enter a name for your character, up to 24 characters, or click
   **Use "Traveler"**. If a name cannot be used, the screen says why. The characters may
   address you by your name, and it appears on screen, in the journal, the save slots and
   the ending.
3. You start at the castle entrance. The objective in the top left corner and the journal
   (**J**) always show what to do next. The top right corner shows your health and whether
   the local model is ready.

The game runs offline. The characters' lines come from a language model that runs on your
computer. If the model is switched off in the settings, still loading or not available, they
answer with written lines, and every quest can still be finished. The game has no sound.

## Controls

| Input | Action |
|---|---|
| W A S D / arrow keys | move, relative to the camera |
| hold right mouse button + move the mouse | turn the camera |
| mouse wheel | zoom |
| hold Shift / Space | run / jump |
| left click on a friendly character | talk (your character walks there first if needed; any movement key cancels) |
| left click on a character who could be fought or talked to | a small menu: **Talk** or **Attack** |
| left click on an enemy you are fighting | attack (walks into reach first if needed) |
| left click on an object | use it: doors, chests, books, desks, altars, seals and more (walks there first if needed) |
| E | use the object or talk to the character in reach. **E** talks even during a fight |
| F | strike the nearest foe in reach |
| I or Tab / J | inventory / journal |
| Q | drink a healing potion |
| Esc | pause menu, or close the open panel, menu or conversation |
| F5 / F9 | quick save to slot 1 / quick load slot 1 |
| F3 | show or hide the AI debug overlay (how the last conversation turn was handled) |

Hovering the mouse over a character or object highlights it and shows what a click does.
When something is in reach, the screen shows **[E]** and what it does. While a conversation
or a menu is open, clicks and keys go to it, not to the world.

## Talking

Type anything into the conversation box and press Enter or click **Send**. The buttons
above the box suggest things to say: a click puts the line into the box, where you can change
it before you send it. While the local model writes a reply, the panel shows that the
character is thinking; this can take several seconds. **Close** or Esc ends the conversation.

You can ask about the castle, the past, the other characters, or what you have found. You
can show the characters your evidence by talking about it. They only know what their
characters would know, and some will only speak about certain things once you have found
proof. Some decisions ask you to confirm them in a separate menu before they happen. Others,
such as a threat, an attack or an offer, take effect as soon as you say them, so choose your
words with care.

The characters remember earlier conversations, and they notice how you treat them.

The model is small. Now and then a character adds a detail that is not true, or repeats a
hint. The game's own messages and the journal are always right.

## The three levels

* **Level I: The Silent Kingdom** (the ground floor). The moonlit courtyard, the
  barracks, the chapel and the great library. A sealed staircase leads upward.
* **Level II: The Forgotten Truth** (the upper floor). The royal chambers, where the
  truth was hidden in three pieces. Something still keeps watch over the throne.
* **Level III: The Heart of Darkness** (below the castle). Catacombs, ancient seals and
  the prison of the Shadow. It is dark down there on purpose.

The top left corner shows the level and the place you are in. The first time you enter a
place, a short description appears. It is written by the model, or is a written line when
the model is busy.

Locked doors and seals open only when you have what they need. There is always a way
forward: read the journal, read what you find, and talk to people.

## The journal and the inventory

The journal (**J**) has one section per level with its steps: done steps are marked
[done], the current one >. It also lists the pieces of the truth you hold, notes on what
you have read and heard, and the latest events.

The inventory (**I** or Tab) shows what you carry. Some items can be read again from there
(**Read**), and a healing potion can be drunk (**Drink (Q)**).

Some objects ask a question in a small menu first. **Step away** or Esc leaves without
choosing.

## Hints (no answers)

* Read everything. Books, inscriptions and notes contain what the puzzles ask for.
* Compare accounts. Not everything written down is true.
* Some guardians can be overcome without a sword, if you know the right words or the right
  name.
* A wrong guess in an experiment can hurt. Read the notes first.
* Your choices about the people you meet matter later.
* There is more than one way to end the story. Which ones are open to you depends on what
  you have learned and how you acted.

## Combat

Fights are simple. Click a foe (your character walks into reach first), or press **F** when
you are close. Each blow is resolved by the game's rules, and a foe that still stands
strikes back. The health bars show how the fight stands. Healing potions restore health;
there are not many of them. If your health reaches zero, the game is over, and the ending
screen offers **Load a Save**.

## Saving

The game saves itself in the autosave slot each time you pass into another area of the
castle. **Continue** on the title screen loads the autosave. In the pause menu (**Esc**),
**Save Game** writes one of three slots and **Load Game** loads one of them or the
autosave. You cannot save once the story has ended. Saves from the earlier version of the
game load where possible.
