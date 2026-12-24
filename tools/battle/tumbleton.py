"""The First Battle of Tumbleton. Generate the story, speech deck and optional local voice recordings."""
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
     'Watch the Hightowers.|Mind the queen’s flank.|Keep sight of the caltrops.|The Reach is watching.|Stay on our side of the ford.',
     'Seven save me!|Mother have mercy!|They drew blood!|Gods, the pain!|I felt that one!',
     'One less Green.|The Stranger takes him.|Another for the ravens.|That one won’t see Oldtown.|Another oath kept.',
     'Tumbleton stands!|The Blacks have won!|The Reach remembers!|The queen still holds the road!|The green banners fall!',
     'The Greens are through.|We’ve lost the ford.|Tumbleton is theirs.|The Hightowers have us.|The queen’s road lies open.'],
    ['For King Aegon!|For the Greens!|Oldtown!|For House Hightower!|For the king’s peace!',
     'Find the Hightower banners.|Keep the king’s road clear.|Watch the northmen.|Beware the Blacks.|Mind the riverbank.',
     'Warrior, give me strength!|Seven hells!|Gods, that cut deep!|That one struck home!|I’m bleeding!',
     'One less Black.|That’s one for Oldtown.|Another for the Stranger.|His watch is done.|The king has one less foe.',
     'The king has Tumbleton!|Oldtown carries the day!|The Blacks have broken!|The green banners stand!|The road to the capital is ours!',
     'The Blacks hold firm.|The queen has the crossing.|The banners are down.|Tumbleton stands against us.|We’ve failed the king.']
]
ROLES = [
    ['On my shield!|Take the gate!|Follow the red sword!',
     'Kneel behind your shields.|Bind the line together.|Cover the smallfolk.',
     'My shield arm!|My mail split!|Hold my place!',
     'Off my blade.|He struck too high.|My guard held.',
     'Unbar the market gate.|Ring the sept bells.|Bring our wounded home.',
     'Get the children out.|Bar the keep.|Guard the last cart.'],
    ['Longtable, forward!|Lower your points!|Run them through!',
     'Brace the butts.|Keep a spear between you.|Leave room to thrust.',
     'My hand’s gone numb!|I need a fresh shaft!|Someone take this spear!',
     'Clean through the rings.|He ran onto my point.|I’ve still got my spear.',
     'Stack the spears.|Send word to Longtable.|The Merryweathers held.',
     'Break the shafts.|Fall back by pairs.|Form a hedge at the gate.'],
    ['Loose on the run!|Take the high bank!|String your bows!',
     'Pick their captains.|Count your shafts.|Shoot when they turn.',
     'My drawing hand!|Cover me while I bind it!|I can still shoot!',
     'Through the visor.|That was my last good shaft.|Just below his gorget.',
     'Fetch the arrows.|Let the bowstrings down.|Tell Bitterbridge we held.',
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
    ['Thrust together!|Make way for the pikes!|Drive them uphill!',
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
     'Back to the Hightower camp.|Easy, Cindermaw.|Fold your wings, old beast.',
     'Back across the Mander.|Climb into the clouds.|Take us south, Cindermaw.']
]
RANK_LINES = [
    ['Footly men, with me!|Up the bank for the queen!|Black banners forward!|For the market square!|Winter Wolves, now!',
     'They have the rise!|The bridge is lost!|Back from the ford!|We’re losing the riverbank!|The Greens have the high ground!',
     'The Mander’s up!|The ford’s going under!|Keep the strings dry!|Get up to the bridge!|The current’s taking our dead!',
     'A shadow from Oldtown!|Cindermaw’s coming round!|It’s Ashwing, hold your fire!|Green dragon overhead!|Away from the flames!',
     'Bring the maester!|Put him on my shield!|He’s one of Lord Footly’s!|Stop the blood with my cloak!|Can you hear the sept bells?',
     'Where are the Winter Wolves?|Hold for the queen!|The market’s behind us!|Keep the black banner up!|I see the caltrops!'],
    ['Hightower, forward!|The king’s men, with me!|Oldtown to the ford!|Over the wall for Aegon!|The Reach rides with us!',
     'Their wolves have the hill!|They took the ford!|Black banners on the bridge!|The crest is lost!|They’ve cut us off at the water!',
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
    ('The Dance of the Dragons', 'In 130 AC, a stranger at the gates of Tumbleton can tell which claimant a man serves by the colour of a ribbon. Green for Aegon the Second. Black for his half-sister Rhaenyra, who sits the Iron Throne in King’s Landing. The ribbons cost a copper each. This morning the haberdasher sold out of both.'),
    ('House Footly', 'Lord Footly’s seat guards a market town on the Mander. The smiths have hammered out thousands of iron caltrops, the very device on his arms. They lie beneath a skin of mud on the southern approach. Only the drovers know which lanes will still take a horse.'),
    ('The host of Oldtown', 'Lord Ormund Hightower has brought the might of Oldtown up through the Reach. Beyond his spears flies the blue dragon Tessarion. Behind him lies Bitterbridge. Every refugee who made it here before the gates shut has a different account of that town’s last night.'),
    ('The Winter Wolves', 'Under the walls, the men of Longtable share their fires with the Winter Wolves. One of the northmen has taken off his boots. When a boy asks why, he gives them to him. “A long walk home for you,” he says.'),
    ('A promise from Dragonstone', 'Two dragonseeds have come to the queen’s aid. Hugh Hammer rides Vermithor, the Bronze Fury. Ulf White rides Silverwing. A fishwife has put a silver stag on the pair driving the Hightowers back to Oldtown before the market bell rings noon.'),
    ('The black standard', 'The market is still standing when the black banners move out from the walls. In the first ranks a man of House Caswell carries a broken green spear. He brought it all the way from Bitterbridge. He says he knows where the other half belongs.'),
    ('At the ford', 'The Mander is rising. A boy on the bridge calls out the depth by the stones that disappear. When the last one goes under, the wagons will have to take the high road past the sept. Both armies can hear him count.'),
    ('Before the betrayal', 'Here the maesters set down their quills. This telling puts two more dragonseeds above the field, one sworn to either side. Will you keep the market safe beneath the black banners, or open the road to King’s Landing for the Greens?'),
    ('The Blacks hold Tumbleton', 'The last green standard slips away beyond the ford. On the steps of the sept a woman begins to read the names of the missing. By the time she reaches the men of Longtable, the market square has filled again.'),
    ('The Greens take the crossing', 'The Hightower men reach the gate before the last cart can pass. A green ribbon goes up on a spear above the market. Lord Footly’s steward surrenders the keys to a knight too young to remember a summer without a king named Viserys.'),
    ('The account of the maesters', 'In the histories, Hugh Hammer and Ulf White turned on the Blacks. The sack that followed made the name Tumbleton a byword for treachery. What happened on your field is another telling of the Dance.')
]

BIOS = [
    'A bastard of the Reach, Jeyne learned the sword in Lord Footly’s yard. She knows which gate will jam if the iron gets hot. Her brothers guard it.',
    'Pate brought a hundred spears down from Longtable for House Merryweather. He has tied a strip of white linen to each shaft so his men can find one another in the smoke.',
    'Ellyn came south with the riverlords’ scouts and stayed to shoot for the queen. From the rise by the sept she can put an arrow through the green cloth on a Hightower lance.',
    'A shipwright’s son from Hull, Gaemon claimed Ashwing in a cave below Dragonmont. The dragon hates the smell of horses. Today the fields below Tumbleton hold thousands of them.',
    'Alys guarded the quays at Oldtown before Lord Ormund called the banners. She has sworn to bring the Hightower colours through the market gate with her own hands.',
    'Wat once poled a barge up the Honeywine. Now he teaches the king’s levies to set their spear butts in the mud and wait for the Winter Wolves to come within reach.',
    'Meg won a yew bow at the Ashford fair. A knight of House Peake offered a silver stag for every black pennon she could bring down. She has been counting them since dawn.',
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
    args = parser.parse_args()
    records = compile_script()
    if args.synth:
        bake(records, *args.synth)
