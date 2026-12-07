class_name JournalUI
extends OverlayPanel
## The journal: the three quests of the game (view.quests) as sections with their steps, the fragments of the
## truth the player holds, the notes (documents read, hints heard) and the latest events.

const NOTE_TEXT := {
	"hint:fountain_key": "Old Tomas dropped the brass library key into the broken fountain.",
	"hint:vigil_verse": "The Vigil Verse: first the Sun, then the Moon, last the Star.",
	"hint:hidden_stair": "A hidden stair leads down from behind the throne.",
	"book:chronicle": "Read: Chronicle of Morvane.",
	"book:hollow_night": "Read: On the Hollow Night - Warden Corvin bound the darkness with his life.",
	"book:vigil_verse": "Read: The Vigil Verse - Sun, Moon, Star.",
	"book:guard_roll": "Read: Roll of the Morvane Guard - the Captain of the Guard was Sir Gareth Vane.",
	"book:guard_oath": "Read: Oath of the Morvane Guard - the words the stone guardians were made to answer.",
	"book:watch_log": "Read: Sir Aldric's Watch Log - he barred the lower stair by order of the council.",
	"book:book_of_the_lost": "Read: Book of the Lost - Bran the mason, Maelis the healer, Edwin the page.",
	"book:isolde_portrait": "Read: Lady Isolde's portrait - she hid something beneath the third star of her desk.",
	"book:lab_notes": "Read: The Alchemist's Notes - the crystal wakes with the silver vial, three drops.",
	"book:isolde_journal": "Read: Isolde's Journal.",
	"book:royal_decree": "Read: The Royal Decree.",
	"memory:hollow_night": "Seen: the Memory of the Hollow Night - the council ordered the ritual; Corvin gave himself to stop it.",
}
const EVIDENCE := {"isolde_journal": "Isolde's Journal", "memory_crystal": "Memory Crystal", "royal_decree": "Royal Decree"}
const ROMAN := ["", "I", "II", "III", "IV"]

var sections: Array = []   # the quest ids shown, in order (tests)


func show_journal(state: Dictionary) -> void:
	var who := str(state.get("player_name", ""))
	title.text = ("Journal of " + who if who != "" else "Journal") + "  -  The Curse of Morvane"
	clear_content()
	sections.clear()
	var quests: Array = state.get("quests", []) if state.get("quests") is Array else []
	if quests.is_empty():
		_flat_journal(state)  # a state without quest sections (older saves, tests): the step list as before
	for q: Dictionary in quests:
		_quest_section(q, str(state.get("stage", "")))
	_evidence(state)
	var notes: Array = state.get("notes", [])
	if not notes.is_empty():
		label("Notes", 22, UITheme.GOLD)
		for n in notes:
			label("  - " + str(NOTE_TEXT.get(n, n)), 17)
	var history: Array = state.get("history", [])
	if not history.is_empty():
		label("Recent events", 22, UITheme.GOLD)
		for h in history.slice(maxi(0, history.size() - 6)):
			label("  - " + str(h), 16, UITheme.DIM)
	open()


func _flat_journal(state: Dictionary) -> void:
	label("Quest", 22, UITheme.GOLD)
	for entry in state.get("journal", []):
		var done: bool = entry.get("done", false)
		label(("  [done]  " if done else "  >  ") + str(entry.get("text", "")), 18, UITheme.DIM if done else UITheme.PARCHMENT)


## One quest: "Level II: The Three Fragments of Truth", its state, then its steps ([done], the current one
## (view.stage) marked >, the others dimmed).
func _quest_section(q: Dictionary, stage: String) -> void:
	var level := int(q.get("level", 0))
	var roman: String = ROMAN[level] if level > 0 and level < ROMAN.size() else str(level)
	var done := bool(q.get("done", false))
	var active := bool(q.get("active", false))
	sections.append(str(q.get("id", "")))
	var head := label("Level %s: %s" % [roman, str(q.get("title", ""))] + ("  (complete)" if done else ""), 22,
		UITheme.GOLD if active or not done else UITheme.DIM)
	head.name = "Quest_" + str(q.get("id", ""))
	var steps: Array = q.get("steps", [])
	var current := ""
	if active:
		for step: Dictionary in steps:
			if str(step.get("id", "")) == stage or (current == "" and not bool(step.get("done", false))):
				current = str(step.get("id", ""))
				if current == stage:
					break
	for step: Dictionary in steps:
		var step_done := bool(step.get("done", false))
		var line := str(step.get("text", ""))
		if step_done:
			label("  [done]  " + line, 17, UITheme.DIM)
		elif str(step.get("id", "")) == current:
			label("  >  " + line, 18, UITheme.PARCHMENT)
		else:
			label("  -  " + line, 17, UITheme.DIM.lightened(0.15) if active or done else UITheme.DIM)


func _evidence(state: Dictionary) -> void:
	var held: Array = state.get("evidence", []) if state.get("evidence") is Array else []
	if held.is_empty() and not state.has("evidence"):
		return
	label("Fragments of the truth (%d / 3)" % held.size(), 22, UITheme.GOLD)
	for id in EVIDENCE:
		var have: bool = id in held
		label(("  [held]  " if have else "  -  ") + str(EVIDENCE[id]) + ("" if have else "  (not found)"), 17,
			UITheme.PARCHMENT if have else UITheme.DIM)
