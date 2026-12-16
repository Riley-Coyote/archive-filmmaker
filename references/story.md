# Finding the story

## Making an original story

What becomes possible when shots from unrelated films share a world? Decide whose experience we follow and what changes for them. For an essay, find a question the pictures can argue over. Give the film a premise someone could retell without naming an archive or a decade.

Search for performances and actions. A pause before answering, a hand leaving a switch, or a crowd looking up can carry a scene. Listen beyond the catalogue description. Cast the other side of a conversation from a different reel. A weather report might become a love letter. A school demonstration might supply the living pulse of a fictional character.

Edit for the feeling the viewer asked for. In comedy, let a solemn explanation collide with an absurd consequence and give the reaction room. In horror, establish what should happen, then let a sound arrive before its cause. For tenderness, show someone taking an action they could only have learned from the other person. Find a different device when the material suggests one.

Check the cut. What did the edit make happen that nobody filmed? If the only answer is that the clips share a topic, rethink who is acting on whom. If the words explain the entire premise, try letting a picture or sound carry a decision. A single reel can be enough when its meaning really changes.

Identify fiction in the film or its presentation. Distinguish original writing from found dialogue in the notes. Prefer staged performances, objects and anonymous figures for invented roles. Never use real people's private moments to imply sensitive events, diagnoses or approval. Preserve sources, rights checks and credits for every genre.

## Following a real story

Begin with one thing that can be seen or heard. Write three private search leads, each coming at it from a different direction. A boy waves from a departing train. A railway clerk punches the last ticket of a shift. A station announcement addresses people on an empty platform. Search each action, the period vocabulary and the specific place or maker when known. A search idea is never evidence.

Follow the record sideways. A frame may show a place name. A catalogue entry might identify the photographer, an adjacent reel, the date on a sound cylinder or a letter in another collection. Trace a second source through that detail. Separate what the record establishes from an interpretation. Keep competing dates visible until resolved. Never supply missing words, identities or a causal connection on the strength of a visual match.

Keep a short private record for a factual piece. For each consequential claim or quotation, capture the actual wording, source URL, page or tape time, and any uncertainty. Check surrounding speech before cutting quotes. Reconstruction and metaphor should be legible as such. If a claim cannot be established, rewrite or remove it.

Review candidates as small stories. Which shot holds attention without an explanation? What can only be understood after the second image or sound? Where should the camera remain after the action is over? Try the strongest moment in two positions. Watch what the change does to the meaning.

When offering ideas, give each a working title, one real image or sound linked to the item, and what changes by the end. Vary the premise, perspective or way time works. Avoid asking people to choose between filters.

For a revision, translate the note into an edit that can be heard or seen. “Lonelier” might mean staying on the empty platform through the next announcement. “Too sentimental” might mean losing the score and retaining the station noise. Make a short comparison if a choice matters. Keep accepted notes in the project when useful. Carry preferences into other projects only at the person's request.

## Looking beyond familiar clips

Search for the thing that happens on screen. A family reel can catalogue a hammock at 01:02 under the title *Jim as a Baby*. For the future as people used to sell it, try a sales convention, model kitchen or dealer demonstration. Also look for home movies, school discussion films, screen tests and unused takes. A familiar event can have an unfamiliar vantage point.

```sh
python3 "$AFM" scout hammock "backyard swing" --kind video --obscure --out backyard.json
python3 "$AFM" scout dishwasher "sales training" --sources ia --obscure --commercial --out dealers.json
```

The preference widens the candidate pool and ranks within each library and search phrase. Internet Archive film searches include additional home movies, outtakes and instructional records, including material outside the default collections. Look at the uploader, licence, subject, original credits and shot list before fetching anything. Never treat an upload as proof of ownership. Keep the same consent, licence and credit checks. When using other archives, format clues in titles can help even where no counts exist.

Each result can give its reasons under `extra.discovery`. A count refers only to the archive’s download field for that copy. It cannot establish unique viewers or circulation elsewhere. Missing counts get no rarity bonus. Newly uploaded duplicates of famous films can have small counts. Check for another copy, inspect the frames and prefer a genuinely unexpected moment. If nothing fits, report the limit honestly and try a different action or collection.

Use `--obscure` for one search or set `AFM_OBSCURE=1` for a session on request. Both `scout` and `search` accept `--no-obscure` to override it. Changing someone’s shell profile is unnecessary.
