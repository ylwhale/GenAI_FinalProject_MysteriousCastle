# STORY: Mysterious Castle: The Curse of Morvane

This is the story bible of the three-level expansion. Everything here is either implemented
as game data (`content/world.json`, `content/knowledge/`, `content/action_lines.json`) or
used as the character briefs in the prompts. The rules that decide what can happen are in
SPEC.md §2.3–§2.6 and in `backend/engine/rules.py`; this file only tells the story they
enforce. Spoilers throughout. GAMEPLAY_GUIDE.md is the spoiler-free version.

## 1. Relationship to the earlier story

The homework game (HW6/HW7) and the first version of this project told a short tale: a
traveller earns Sir Aldric's trust, finds the Rune of Dawn in the Great Library and frees
the Shadow, once Warden Corvin, in the crypt. That tale is kept as the first act. The
expansion changes three things and documents them here:

| Earlier version | Expansion | Why |
|---|---|---|
| The Hollow Night was forty years ago | It was **three hundred years ago**; the curse keeps the castle's people from ageing, leaving or dying | The new background story; it also explains why Aldric, Elowen and Tomas are still alive |
| A darkness "rose from beneath the castle" | The darkness is the **Heart of Dawn**, a healing artifact the royal council tried to turn into a weapon | The new background story |
| Corvin was the "mage-guardian" whom everyone honoured | The council **blamed Corvin** for the catastrophe and rewrote the records; the truth has to be uncovered | The investigation that drives Levels I and II |
| The Rune of Dawn opened the crypt seal and was offered to the Shadow | The Rune of Dawn opens the **sun seal of the Eastern Staircase**, and is offered to Corvin in the ritual of the peaceful ending | The rune keeps both of its roles, spread over the longer quest |

## 2. Background

Three hundred years ago Castle Morvane guarded the northern pass. It was ruled by **Lady
Isolde Morvane**, a scholar who loved the stars more than the sword. Beneath the castle lay
the **Heart of Dawn**, a crystal that healed the sick, warmed the fields and kept the pass
safe. Nobody knew what it cost.

A war came from the south. The **royal council** proposed to use the Heart to make an army
that could not die. Isolde hesitated and then agreed: she believed it was the only way to
save her people. The ritual was prepared in secret in the Alchemy Laboratory and the crypt.

**Warden Corvin**, the castle's guardian, studied the Heart for the ritual and learned its
price: it heals by taking. It feeds on memories and souls, and a deathless army would have
emptied the whole kingdom to sustain it. He begged the council to stop. When they refused,
he went down to the Heart on the night of the ritual with the captain of the guard,
**Sir Gareth Vane**, to break the circle.

They were too late. The ritual tore open, and the Heart began to drink every soul in the
castle. Isolde sealed the lower halls with her own sun-seal; Corvin bound the Heart's hunger
with his own life and stood between it and the world. That night is called the **Hollow
Night**. Corvin was twisted into **the Shadow**. Gareth was emptied and became **the Hollow
Knight**. Three souls who were in the lower halls that night, the mason **Bran**, the
healer **Maelis** and the page **Edwin**, were caught in the Heart and still wander the
Chamber of Lost Souls.

The council survived. To hide their part they wrote the official **Chronicle**, which says
that Corvin stole the Heart and loosed the darkness. They ordered the warden's letters
burned and the council's stair behind the throne walled up. **Sir Aldric**, a young knight
then, obeyed: he barred the lower stair, burned the letters and swore to keep the story.
Isolde wrote the truth in her private journal and died within the year; her apprentice
**Elowen** kept a hidden account in the library; the mason Bran had told his son **Tomas**
where the council's secret stair ran.

The curse holds the castle in one endless night. Nobody inside ages and nobody can leave;
the dead cannot rest. Travellers come, hear the official story, and go down to kill the
monster. None has come back up.

## 3. The player

An unnamed traveller (the player chooses the name) arrives at the outer gate seeking
shelter from the fog. They are told a simple story: a monster lives beneath the castle,
kill it and the curse ends. What they find instead is a crime three hundred years old.
They decide what the truth is worth, whom to forgive and what becomes of the Heart.

## 4. Characters

| Character | Role and arc | Speaking style | Knows (and may tell) | Must not tell |
|---|---|---|---|---|
| **Sir Aldric**, Knight of the Gate | The guilty guardian. Loyal, disciplined, weary. He tells the official story at first. Confronted with the three fragments he confesses; his arc is guilt, confession and, depending on the player, redemption | Formal and terse, archaic touches ("stranger", "aye", "by my oath"), short sentences | the curse, the Shadow as the council described it, the gate, the guard; after the confession: that he burned Corvin's letters and barred the stair on the council's order | the truth before he is confronted with the evidence; where the hidden stair is, before Tomas has told of it or its door is open |
| **Archivist Elowen**, Keeper of the Great Library | The keeper of knowledge. Isolde's apprentice, precise and cautious; she has long suspected the Chronicle is false and helps the player read the records | Measured, scholarly, fond of verses and exact words | the library, the Vigil Verse and the braziers, the two accounts of the Hollow Night, Isolde's scholarship, the Rune of Dawn | what is in the upper floor or the crypt before the player has been there; the council's decree before it is found |
| **Old Tomas**, Groundskeeper | The reluctant witness. Chatty, nervous, superstitious. His father Bran, the castle mason, built the council's hidden stair and was lost on the Hollow Night | Rustic and rambling ("mind you", "bless me") | the courtyard, the fountain and the lost brass key, the chapel, his father, the stair behind the throne (once the player holds the royal decree) | the passage before the player holds the decree |
| **Lady Isolde Morvane** | The tragic ruler. She approved the ritual to save her people and sealed the Heart when it failed. She is not met alive: she speaks through her portrait, her journal and the memory in the Hall of Memories | (written) warm, grieving, exact | (journal) her consent, her fear, the sealing, her hope that someone would free Corvin | — |
| **The Hollow Knight**, once Sir Gareth Vane | The forgotten soldier. Captain of the guard, emptied by the Heart; he guards the royal decree in the throne room without knowing why | Slow, hollow, repeats fragments of old orders, speaks of "the captain" as of someone else | his orders: guard the throne, let no one take the decree | his own name, until the player speaks it, having read it on the Roll of the Guard and seen the memory of that night |
| **The Shadow**, once Warden Corvin | The fallen protector. Bitter, distrustful, half-remembering; he has held the Heart's hunger for three hundred years and every traveller so far came to kill him | Hollow and fragmented, short ominous phrases, sometimes speaks of himself in the third person | the Heart, the binding, the crypt, his pain; more of his own past as the player shows what they know | how to break the curse before the first seal is lit; the vigil before the player has understood his sacrifice |

Sir Aldric, Elowen, Tomas and the Shadow speak of the captain of the guard without his name
until the player has read the Roll of the Guard. They say who the Hollow Knight once was only
after the player has been to the throne room and has seen the memory (or the Knight has
remembered himself).

Minor figures: the **stone guardians** of the Hall of Guardians (two statues that wake when
struck and stand aside for the Oath of the Guard), and the three **lost souls** (Bran,
Maelis, Edwin), who can be remembered by name.

## 5. Narrative progression

### Level I: The Silent Kingdom (ground floor)

The traveller meets Sir Aldric at the gate. He speaks of the Shadow beneath the castle and,
if asked with respect, gives the iron key of the portcullis. Inside lie the moonlit
courtyard with its broken fountain, the guard barracks, the abandoned chapel and the Great
Library. Old Tomas admits he dropped the library key in the fountain. In the library the
official **Chronicle of Morvane** blames Corvin, while Elowen's **hidden account** says he
gave his life to bind the darkness: the first crack in the story. The barracks keep the
**Roll of the Guard** (the captain's name, Gareth Vane) and the **Oath of the Guard**; the
chapel keeps the **Book of the Lost** (Bran, Maelis, Edwin). Lighting the braziers in the
order of the Vigil Verse opens the reliquary and yields the **Rune of Dawn**, which opens
the sun seal of the **Eastern Staircase**. As the seal fades, a voice rises from below:

> "Another traveler carrying another lie. Before you raise your sword against me, ask your
> guardian what he did on the night the kingdom fell."

### Level II: The Forgotten Truth (upper floor)

The stair leads to the royal galleries above the courtyard and to the abandoned royal
chambers. Three fragments of the truth are hidden there:

1. **Isolde's Journal**: in the royal bedchamber, in a secret drawer of her writing desk.
   The inscription on her portrait in the Royal Hall tells where it opens.
2. **The Memory Crystal**: in the Alchemy Laboratory, dormant inside the council's
   apparatus. The alchemist's notes name the reagent that wakes it; a wrong one bursts in
   the player's face. Placed on the pedestal in the Hall of Memories, it replays the Hollow
   Night: Corvin begging the council to stop, the captain of the guard at his side (the memory
   does not name him), Isolde sealing the lower halls, Corvin binding the Heart's hunger.
3. **The Royal Decree**: in the throne room, guarded by the Hollow Knight. It orders the
   records rewritten and the warden blamed, and the council's stair behind the throne
   walled up. The Knight can be defeated, or reminded of who he was: speaking his name,
   learned from the Roll of the Guard in the barracks, once the player has also seen him in
   the memory, makes him lower his sword. (Isolde's journal calls him Captain Vane, but only
   the Roll counts as knowing his name.)

With the three fragments the player returns to Sir Aldric. Faced with the evidence, he
confesses. The player decides: **forgive** him, **condemn** him, or **persuade him to help**
end the curse (he then teaches the Oath of the Guard). Only then does the passage behind the
throne give way: the **Hidden Staircase** down to the depths.

### Level III: The Heart of Darkness (underground)

The **Ancient Catacombs** hold the **Seal of Truth**, which asks one question: who brought
the night upon Morvane? The **Chamber of Lost Souls** holds the **Seal of Mercy** and the
three souls. The **Hall of Guardians** holds the **Seal of Courage** and two stone guardians
who bar the way to **Corvin's Prison**. Beyond the prison lies the **Heart of Dawn
Chamber**. A lever in the catacombs opens a trapdoor up to the chapel, a shortcut home.

The Shadow distrusts the traveller and speaks as the evidence allows: what the player shows
him of the journal, the decree and the memory changes what he says. Showing that one has
seen his memory and understood his sacrifice earns his trust. The three seals and the Rune
of Dawn make the peaceful ritual possible; the sword makes another ending possible; and
standing before the Heart, the traveller can choose a third.

## 6. Endings

| Ending | What happens | Requires (enforced by the engine) |
|---|---|---|
| **A. The Dawn of Redemption** (`peaceful_victory`) | Corvin remembers his name, the Rune of Dawn completes Isolde's sealing in reverse and the Heart releases what it took. The souls rest, sunlight returns to Morvane, and the Chronicle is rewritten: Corvin was the kingdom's true protector | all three seals lit, the Rune of Dawn carried, the Shadow alive, and the player's offer of peace to him |
| **B. Victory at a Cost** (`combat_victory`) | The Shadow falls, the binding breaks and the player shatters the Heart. The curse ends, but every memory and soul inside the Heart is destroyed with it. The traveller walks out of a silent, empty castle | the Shadow defeated in combat, then the Heart destroyed in its chamber |
| **C. The Eternal Guardian** (`eternal_guardian`) | The traveller takes Corvin's burden: neither destroying nor releasing the Heart, but holding it. Corvin is freed; the traveller becomes the castle's undying guardian. The last scene shows another traveller arriving at the gates | the Seals of Truth and Courage lit, Corvin's trust earned, the Shadow alive, and an explicit confirmed choice at the Heart |
| Defeat (`defeat`) | The traveller falls; the castle keeps its night | health reaches 0 |

The choices made along the way (Aldric's verdict, the Hollow Knight's fate, whether the
lost souls were remembered, how many blows were struck) are recorded in the game state and
retold, deterministically, in the epilogue of every ending. The language model only writes
the epilogue's opening and closing atmosphere and is checked against the record.
