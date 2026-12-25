"""The First Battle of Tumbleton. Generate the story, speech deck and optional local voice recordings.
The Greens hold the town and the Blacks attack, as in the television telling. The book has it the other way round.
--changed-from bakes only the lines that differ from an older copy of this file."""
import argparse
import json
from pathlib import Path

from dialogue import HERO, RANKS, PROJECT, bake

# Each battle call has a role-specific phrase and a tactical or faction-specific response.
# Order matches Heroes and the event and point masks in StrandDialogue.cpp.
SPEAKERS = ['Jeyne Flowers', 'Pate of Longtable', 'Ellyn Rivers', 'Gaemon Waters',
            'Alys of Oldtown', 'Wat the Pike', 'Meg of Ashford', 'Aethan Flowers',
            'Footly man', 'Hightower man']
CALLS = [
    ['For Queen Rhaenyra!|For the Blacks!|For the Iron Throne!|For Tumbleton!|For House Footly!',
     'Watch the Hightowers.|Mind the queen’s flank.|Keep sight of the caltrops.|The Reach is watching.|Keep to the shallows.',
     'Seven save me!|Mother have mercy!|They drew blood!|Gods, the pain!|I felt that one!',
     'One less Green.|The Stranger takes him.|Another for the ravens.|That one won’t see Oldtown.|Another oath kept.',
     'Tumbleton is ours again!|The Blacks have won!|The Reach remembers!|The queen has the road!|The green banners fall!',
     'The Greens still hold the gate.|We’ve lost the ford.|Tumbleton is theirs.|The Hightowers have us.|The queen’s road is closed.'],
    ['For King Aegon!|For the Greens!|Oldtown!|For House Hightower!|For the king’s peace!',
     'Find the Hightower banners.|Keep the king’s road clear.|Watch the northmen.|Beware the Blacks.|Mind the riverbank.',
     'Warrior, give me strength!|Seven hells!|Gods, that cut deep!|That one struck home!|I’m bleeding!',
     'One less Black.|That’s one for Oldtown.|Another for the Stranger.|His watch is done.|The king has one less foe.',
     'The king has Tumbleton!|Oldtown carries the day!|The Blacks have broken!|The green banners stand!|The road to the capital is ours!',
     'The Blacks are through.|The queen has the crossing.|The banners are down.|Tumbleton is lost to us.|We’ve failed the king.']
]
ROLES = [
    ['On my shield!|Take the gate!|Follow the red sword!',
     'Kneel behind your shields.|Bind the line together.|Cover the smallfolk.',
     'My shield arm!|My mail split!|Hold my place!',
     'Off my blade.|He struck too high.|My guard held.',
     'Unbar the market gate.|Ring the sept bells.|Bring our wounded home.',
     'Get the children out.|Back to the river.|Guard the last cart.'],
    ['Longtable, forward!|Lower your points!|Run them through!',
     'Brace the butts.|Keep a spear between you.|Leave room to thrust.',
     'My hand’s gone numb!|I need a fresh shaft!|Someone take this spear!',
     'Clean through the rings.|He ran onto my point.|I’ve still got my spear.',
     'Stack the spears.|Send word to Longtable.|The Merryweathers held.',
     'Break the shafts.|Fall back by pairs.|Form a hedge at the ford.'],
    ['Loose on the run!|Take the high bank!|String your bows!',
     'Pick their captains.|Count your shafts.|Shoot when they turn.',
     'My drawing hand!|Cover me while I bind it!|I can still shoot!',
     'Through the visor.|That was my last good shaft.|Just below his gorget.',
     'Fetch the arrows.|Let the bowstrings down.|Tell Bitterbridge we’re inside.',
     'Save a shaft for the road.|Run for the hedges.|Leave the quivers.'],
    ['Ashwing, dive!|Over the rooftops!|Cut across their van!',
     'Ashwing, bank left.|Keep clear of the sept.|Burn the green line.',
     'Hold steady, Ashwing!|A bolt in the wing!|I’m slipping in the saddle!',
     'Ashwing found his mark.|His banner caught first.|Nothing left but ash.',
     'Home, Ashwing.|Circle the market once.|Land beyond the walls.',
     'Climb, Ashwing.|Find the fleeing carts.|Make for Dragonstone.'],
    ['Oldtown swords, advance!|Round their shields!|Into the breach!',
     'Face the black banners.|Shields to the river.|Wait for my blade.',
     'My sword arm!|I’ve lost a strap!|My helm’s split!',
     'He dropped his guard.|A short cut did it.|My blade rang true.',
     'Keep the peace inside.|Protect the sept.|Bring the prisoners here.',
     'Gather the old guard.|Get our colours clear.|Send a raven south.'],
    ['Thrust together!|Make way for the pikes!|Drive them down the bank!',
     'Keep the points level.|Stand two ranks deep.|Close the gap on my right.',
     'I can’t feel my foot!|I’ve lost my grip!|Pass me a strip of linen!',
     'A foot of steel.|My point took him.|He’ll pull no more oars.',
     'Raise the pikes.|Count the men of the Honeywine.|Water the horses.',
     'Cover the retreat.|Turn the rear rank.|Hold while the horses pass.'],
    ['Bows up!|Shoot past the horse!|Archers, on me!',
     'Aim below the shields.|Wait for the wind.|Take the men in mail.',
     'My bow arm’s hit!|Get me behind the carts!|I can draw with two fingers!',
     'A goose feather for his trouble.|Straight through the leather.|The wind carried it true.',
     'Send a rider to Ashford.|Unstring the bows.|I saved one arrow.',
     'Scatter into the fields.|Take the south track.|Keep your strings dry.'],
    ['Cindermaw, down!|Take the sky!|Across the river!',
     'Cindermaw, breathe.|Leave the tower standing.|Scour the far bank.',
     'Up, Cindermaw!|The saddle’s torn!|My leg’s caught in the chain!',
     'Cindermaw took him.|Fire reached the rear rank.|That shield went up like straw.',
     'Back to the castle.|Easy, Cindermaw.|Fold your wings, old beast.',
     'Over the keep and away.|Climb into the clouds.|Take us south, Cindermaw.']
]
RANK_LINES = [
    ['Footly men, with me!|Up the bank for the queen!|Black banners forward!|For the market square!|Winter Wolves, now!',
     'They have the rise!|The bridge is lost!|Back from the ford!|We’re losing the riverbank!|The Greens have the high ground!',
     'The Mander’s up!|The ford’s going under!|Keep the strings dry!|Get up to the bridge!|The current’s taking our dead!',
     'A shadow from Oldtown!|Cindermaw’s coming round!|It’s Ashwing, hold your fire!|Green dragon overhead!|Away from the flames!',
     'Bring the maester!|Put him on my shield!|He’s one of Lord Footly’s!|Stop the blood with my cloak!|Can you hear the sept bells?',
     'Where are the Winter Wolves?|Hold for the queen!|The market’s just ahead!|Keep the black banner up!|I see the caltrops!'],
    ['Hightower, forward!|The king’s men, with me!|Oldtown to the ford!|To the wall for Aegon!|The Reach rides with us!',
     'Their wolves are in the market!|They took the ford!|Black banners on the bridge!|They’re at the castle gate!|They’ve cut us off at the water!',
     'Back from the Mander!|The river’s rising fast!|The horses can’t cross!|Get to firm ground!|The ford’s too deep!',
     'Black wings above us!|Ashwing’s diving!|That’s Cindermaw, let him pass!|Dragonfire on the right!|Look out above the ford!',
     'Fetch a septon!|He’s still breathing!|Bind his leg above the knee!|Carry him to the tents!|Help me with this knight!',
     'Where is Lord Ormund?|Oldtown holds!|Don’t let the king’s colours fall!|Stay with the Hightower men!|The northmen are coming!']
]


def lines():
    for who, role in enumerate(ROLES):
        for event, phrases in enumerate(role):
            for j, phrase in enumerate(phrases.split('|')):
                for k, response in enumerate(CALLS[who // 4][event].split('|')):
                    parts = [phrase, response]
                    if (j+k+event) % 2:
                        parts.reverse()
                    yield who, HERO[event], 5*j+k+1, ' '.join(parts)
    for side, groups in enumerate(RANK_LINES):
        for event, group in enumerate(groups):
            for k, line in enumerate(group.split('|'), 1):
                yield side+8, RANKS[event], k, line


def deck():
    rows = [(i, event, k, line, f'vo_tb_{i}_{event.split()[0].lower()}_{k:02d}') for i, event, k, line in lines()]
    assert len(rows) == len({r[3] for r in rows}) == len({r[4] for r in rows}) == 780
    return rows


SCENES = [
    ('The Dance of the Dragons', 'In 130 AC, a stranger at the gates of Tumbleton can tell which claimant a man serves by the colour of a ribbon. Green for Aegon the Second. Black for his half-sister Rhaenyra, who sits the Iron Throne in King’s Landing. The ribbons cost a copper each. This week only the green ones are for sale.'),
    ('House Footly', 'Lord Footly’s town guards the Mander, with smiths, a sept and a castle on the hill above the market. The iron caltrop of his house is still carved into the gate. A Hightower banner hangs over it. The smiths have been told to make bolts for the engines on the castle, and nothing else.'),
    ('The host of Oldtown', 'Lord Ormund Hightower has brought the might of Oldtown up through the Reach. He has walled up the lanes, set spearmen at the ford and hauled great scorpions to the castle towers. Every refugee who reached Tumbleton from Bitterbridge has a different account of that town’s last night.'),
    ('The Winter Wolves', 'North of the river, the men of Longtable share their fires with the Winter Wolves. One of the northmen has taken off his boots. When a boy asks why, he gives them to him. “A long walk home for you,” he says.'),
    ('Two lengths of wall', 'Long ago the river took the wall on either side of the gate, and the town rebuilt it in a hurry. Every mason in Tumbleton knows the stones there were laid without lime. One of them slipped out by the postern last night. He is sitting at a black fire now, drawing in the mud with a stick.'),
    ('The black standard', 'At first light the black banners go down toward the broken bridge. In the first ranks a man of House Caswell carries a splintered green spear. He brought it all the way from Bitterbridge. He says he knows where the other half belongs.'),
    ('At the ford', 'Below the gate the Mander spreads over a bed of shingle, and a man can wade it with his shield held high. A boy on the wall calls out how many have reached the near bank. When he stops counting, the gate will shut, and whoever is still outside will stay there.'),
    ('Before the betrayal', 'Here the maesters set down their quills. This telling puts two dragonseeds above the field, one sworn to either side. Will you break the gate and carry the black banners up to the castle, or hold Tumbleton for the Greens until night falls?'),
    ('The Blacks retake Tumbleton', 'The Hightower banner comes down from the keep a corner at a time, because the rope has burned. On the steps of the sept a woman begins to read the names of the missing. By the time she reaches the men of Longtable, the market square has filled again.'),
    ('The Greens hold the castle', 'When the last light goes, the black fires are on the far bank again. Inside the gate, men who shared a shield all day ask each other’s names. Someone has hung a green ribbon on the scorpion that never missed. The road to King’s Landing is still open to the king.'),
    ('The account of the maesters', 'The histories do not agree on who stood inside the walls that day, but they agree on what came after. A dragon turned on its own side, and the sack that followed made the name Tumbleton a byword for treachery. What happened on your field is another telling of the Dance.')
]

BIOS = [
    'A bastard of the Reach, Jeyne learned the sword in Lord Footly’s yard. She knows which gate will jam if the iron gets hot. Her brothers are still behind it.',
    'Pate brought a hundred spears down from Longtable for House Merryweather. He has tied a strip of white linen to each shaft so his men can find one another in the smoke.',
    'Ellyn came south with the riverlords’ scouts and stayed to shoot for the queen. From the shingle below the walls she can put an arrow through the green cloth on a Hightower lance.',
    'A shipwright’s son from Hull, Gaemon claimed Ashwing in a cave below Dragonmont. The dragon hates the smell of horses. Today it is the scorpions on the castle that he should fear.',
    'Alys guarded the quays at Oldtown before Lord Ormund called the banners. She carried the Hightower colours through the market gate herself, and she means to keep them there.',
    'Wat once poled a barge up the Honeywine. Now he teaches the king’s levies to set their spear butts in the shingle and wait for the Winter Wolves to come within reach.',
    'Meg won a yew bow at the Ashford fair. A knight of House Peake offered a silver stag for every black pennon she could bring down. She has been counting them from the wall since dawn.',
    'Aethan first saw Cindermaw feeding on a whale off the coast of the Reach. He swore to Aegon at Oldtown. The chain around his waist was forged from the anchors of two cogs.'
]


def compile_script():
    rows = deck()
    def quote(text):
        return json.dumps(text, ensure_ascii=False)
    out = ['// Generated by tools/battle/tumbleton.py. UTF-8.', 'const FScene Scenes[] = {']
    out.extend(f'\t{{{quote(title)}, {quote(text)}}},' for title, text in SCENES)
    out.extend(['};', 'const char* const Backstories[] = {'])
    out.extend(f'\t{quote(text)},' for text in BIOS)
    out.extend(['};', 'const FSpeech Script[] = {'])
    for i, event, k, line, stem in rows:
        if k == 1:
            out.append(f'\t// {SPEAKERS[i]} - {event}')
        out.append(f'\t{{{quote(line)}, {quote(stem)}}},')
    (PROJECT/'Source/Strand/Core/StrandScript.inl').write_text('\n'.join(out+['};', '']), encoding='utf8')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synth', nargs=2, metavar=('MODEL', 'VOICES'))
    parser.add_argument('--changed-from', type=Path)
    args = parser.parse_args()
    records = compile_script()
    if args.changed_from:
        import importlib.util
        spec = importlib.util.spec_from_file_location('earlier', args.changed_from)
        earlier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(earlier)
        before = {row[4]: row[3] for row in earlier.deck()}
        records = [row for row in records if before.get(row[4]) != row[3]]
        print(len(records), 'lines changed')
    if args.synth:
        bake(records, *args.synth)
