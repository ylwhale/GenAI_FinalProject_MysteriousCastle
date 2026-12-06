class_name JournalUI
extends OverlayPanel

const NOTE_TEXT := {
	"hint:fountain_key": "Old Tomas dropped the brass library key into the broken fountain.",
	"hint:vigil_verse": "The Vigil Verse: first the Sun, then the Moon, last the Star.",
	"book:chronicle": "Read: Chronicle of Morvane.",
	"book:hollow_night": "Read: On the Hollow Night - Warden Corvin bound the darkness with his life.",
	"book:vigil_verse": "Read: The Vigil Verse - Sun, Moon, Star.",
}


func show_journal(state: Dictionary) -> void:
	var who := str(state.get("player_name", ""))
	title.text = ("Journal of " + who if who != "" else "Journal") + "  -  The Shadow Beneath"
	clear_content()
	label("Quest", 22, UITheme.GOLD)
	for entry in state.get("journal", []):
		var done: bool = entry.get("done", false)
		label(("  [done]  " if done else "  >  ") + str(entry.get("text", "")), 18, UITheme.DIM if done else UITheme.PARCHMENT)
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
