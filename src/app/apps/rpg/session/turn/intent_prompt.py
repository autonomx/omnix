"""What the intent model is asked: the families of act a line may be, and the prompt that explains them. The reading itself is ``session/turn/intent.py``."""
from __future__ import annotations
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE
from app.apps.rpg.rules.contracts import CHECK_KINDS as _CHECK_KINDS
from app.prompts import prompt_template

# Each family the pipeline runs, what it means, and the kinds of thing it is aimed at ("" when at nothing).
FAMILIES: dict[str, tuple[str, frozenset[str]]] = {
    "look": ("look around, or at something", frozenset({"", "person", "creature", "item", "place", "spot"})),
    "move": ("go to a place (check sneak: go in unseen, where the hero may not be)", frozenset({"place"})),
    "talk": ("speak to someone, ask them something, or greet them or show them a feeling without words (a nod, a wave, "
             "a bow, a handshake, a hug)", frozenset({"", "person"})),
    "buy": ("buy something on offer, or hire it for a day", frozenset({"", "offer", "item"})),
    "sell": ("sell something carried", frozenset({"item"})),
    "attack": ("attack someone or something", frozenset({"", "person", "creature"})),
    "flee": ("break away from a fight", frozenset({""})),
    "defend": ("guard, hold back or end the turn in a fight; aimed at one of the party, guard them", frozenset({"", "person"})),
    "take": ("pick something up", frozenset({"item"})),
    "drop": ("put something carried down", frozenset({"item"})),
    "give": ("give something carried to someone here (coin given away is lend, with finance give)", frozenset({"item"})),
    "use_item": ("use something carried, read a book or a writing carried (looking it over is look), or throw a bomb, a flask or a thrown weapon at a foe (aimed at what is thrown; "
                 "second_target_id: the foe), or use what heals on a companion (second_target_id: that companion)", frozenset({"", "item"})),
    "equip": ("wear or wield something carried; draw a weapon or take it in hand, in a fight too", frozenset({"item"})),
    "unequip": ("take off something worn", frozenset({"item"})),
    "rest": ("rest or sleep", frozenset({""})),
    "wait": ("let time pass", frozenset({""})),
    "quest": ("take on a quest offered; telling its giver they will do what it asks is this, not talk; when the quest is "
              "already taken on, it is talk with its giver, never a question of which", frozenset({"quest"})),
    "practice": ("practise a skill", frozenset({"skill"})),
    "party": ("invite someone to come along with the hero, or part ways (parting); a romance with them (romance); a marriage, a home or a child with them (kin), or a home of the hero's own here (kin home, aimed at no one)",
              frozenset({"person"})),
    "order": ("give a companion a standing order", frozenset({"person"})),
    "status": ("ask how the hero stands: their health, level, what they carry, skills, or the quests and jobs they "
               "already have and where those lead next; or what is on sale here, asked of no one (wares; only what there is to eat or drink: food; only where a bed "
               "can be had: beds); or say, to no one here, how they wish the story told or to go on (storyteller); or what they have "
               "found out of what others are up to, planning or after (doings)",
               frozenset({""})),
    "ability": ("use one of the hero's abilities", frozenset({"ability"})),
    "grow": ("spend the hero's growth points (a skill's rank, an ability, an attribute), or ask someone here to "
             "install or remove an augment, to retrain the hero (respec) or to teach them a power (learn)", frozenset({""})),
    "explore": ("search the area around for what is hidden, explore the land, go deeper in; or hunt for a creature "
                "to fight (hunt), aimed at it when the line names one; or read the sky for what the weather will do "
                "(forecast; glancing up with no thought of the weather is look)", frozenset({"", "creature"})),
    "provision": ("look for food or water in the wild (hunt, fish, gather, find a stream), drink from "
                  "a tap, fountain, well or stream (forage_water; it needs no such thing in SCENE), fill a waterskin, boil "
                  "water clean, or gather goods out of the ground (dig ore, quarry stone, cut wood, pick herbs, look for "
                  "materials) to sell or make things of",
                  frozenset({""})),
    "ride": ("do something with a ride of the hero's (a horse, a cart, a bike, a car): park it here, take it back "
             "from where it is parked, pour fuel or charge into its tank (fill), or hire it for longer (extend), aimed "
             "at the ride when the line names one; riding or driving somewhere is move", frozenset({"", "item"})),
    "work": ("work for pay here: take on hands' work, a few hours' labour or a day's (quantity: the hours)",
             frozenset({""})),
    "craft": ("what the hero does in a trade, by the craft slot: make an item from the trade goods they carry, at a "
              "forge, workbench, table or hearth here (aimed at the thing to make: one of a trade, an offer like it, or a "
              "thing carried; or at nothing, asking what they can make here); take apart a thing carried; improve a weapon "
              "or a piece of gear carried, with the hero's own hands (a "
              "seller who does it for coin is trade); study a great piece carried (aimed at it); take a lesson in "
              "a trade from someone here (aimed at them); learn a pattern, how one thing is made, from someone here "
              "(aimed at the thing; second_target_id: who teaches it); or give up a trade. Asking what somebody could "
              "teach is talk", frozenset({"", "item", "offer", "person"})),
    "lend": ("borrow money from a lender here (aimed at them), pay a debt back, lend money to someone here to be "
             "paid back, or give someone here money to keep (aimed at them: 'I give her 5 coins'; when SCENE lists giving or lending toward a trouble of theirs, it is undertaking); finance says which, money the amount the line names, quantity the days of a loan the hero "
             "makes", frozenset({"", "person"})),
    "own": ("property and business: rent a room by the week or a house by the month (a night's bed is bought from the "
            "innkeeper: buy), buy a house, stall or workshop, stock the hero's stall with "
            "goods carried (aimed at them), set its margin (quantity: the percent), draw its takings, sell a holding or "
            "give up a rented one, "
            "keep something carried at the hero's room or house or fetch it back (aimed at it), put money into a "
            "seller here (stake, aimed at them) or cash a stake; holding says which, money the amount",
            frozenset({"", "item", "person", "offer"})),
    "wayside": ("deal with an encounter on the road: pay the toll a band asks, help one side of a fight here (aimed at "
                "one of that side) or someone in trouble, stand aside, try what the situation asks, or go on your way; "
                "or go around what a companion scouting ahead spotted",
                frozenset({"", "person"})),
    "check": ("try something risky: persuade, intimidate, deceive, haggle, sneak, climb, pick a lock (a place's door "
              "or a strongbox), recall lore (the hero goes over what they themself know: 'I think back over what I know of "
              "wyverns'), search (a beaten foe too, aimed at it; a spot in SCENE when the line names one: a workbench, a "
              "locker, somebody's case), notice",
              frozenset({"", "person", "creature", "item", "place", "strongbox", "spot", "group"})),
    "pay": ("pay what someone here asks of the hero, aimed at that ask (a witness's price for keeping quiet is one)",
            frozenset({"ask"})),
    "steal": ("steal: pick a person's pocket (aimed at them), take something on offer here without paying (aimed at "
              "the offer or the thing), take what lies here that is someone else's (aimed at it), or rob a strongbox "
              "(aimed at it)", frozenset({"person", "offer", "item", "strongbox"})),
    "law": ("deal with the law, aimed at one of its choices listed in SCENE: pay the fines, turn yourself in, go "
            "quietly or bribe a guard at an arrest; surrender to or bribe bounty hunters; in the cells, wait out the "
            "day, serve the rest, ask for a hearing, pay bail, pick the lock, slip past the turnkey, pay them, talk or lie "
            "them round, or ask a companion for help getting out; break into the evidence chest; give yourself "
            "up to the court on your day; before the court, plead guilty, speak for yourself, tell it a lie, argue "
            "from the law, question a witness, call somebody, offer the judge money or hear the finding; speak for "
            "or against somebody else at their hearing; read the wanted board, take in a wanted "
            "person who yielded, hand them over, or claim a reward", frozenset({"law"})),
    "broker": ("deal with a broker of paid work (a guild, a fixer, a notice board), aimed at one of its choices listed "
               "in SCENE: look at its board for work to be had, join it (the hero asking to be let in, taken on or put on its books, said "
               "to its keeper too) or leave it, take a job posted there, report a job done, collect "
               "what is owed; accepting a job still on a board is taking it there", frozenset({"broker"})),
    "politics": ("work on a polity's government, aimed at one of its choices listed in SCENE: petition an office "
                 "holder on an issue, call in a holder's favour or bribe them for a vote, back a person for a "
                 "vacant office, or buy a person's shares of a corporation; take or stand for an office, ask a ruler "
                 "for a fief, decide a matter at court or order the steward, fight or command in a battle, scout, sally "
                 "or open a gate at a siege, or found a rule of their own", frozenset({"politics"})),
    "word": ("tell the people here something about a deed, aimed at one of its choices listed in SCENE: say a deed "
             "they talk of was yours, tell one of yours grander (only when the line makes it bigger than it was: "
             "telling someone here plainly what you did is talk), deny one, tell them of a deed you claim (a tale), "
             "pass on word they haven't heard, or pay the crier to cry it (only when the line pays or hires someone to "
             "spread it: the hero putting it about themself is a claim or a boast)", frozenset({"word"})),
    "rite": ("an act of faith, aimed at one of its choices listed in SCENE: pray, make an offering (the coin it names "
             "in the money slot), attend a service, be initiated into a faith, renounce one's faith, confess, accept "
             "the penance asked, set out on a pilgrimage, take sanctuary, or attend a funeral held here",
             frozenset({"rite"})),
    "undertaking": ("a hand in what someone here is up to, aimed at one of its choices listed in SCENE (by the choice's "
                    "own id, never the person's): ask to be let in on it, lend a hand with a part of it (coin toward it: money the amount named) or do that part "
                    "so it fails, advise doing it a night "
                    "later or earlier, ask someone about it, warn the one it would land on, tell the watch of it, "
                    "talk one of them out of it, see to what it is for, tell one of them what you know of it, answer "
                    "what one of them holds against you, or leave it; or give or lend someone here coin toward a "
                    "trouble of theirs, when SCENE lists that very choice (the sum in the money slot; giving is never "
                    "a loan to be paid back); or tell someone here of a person who could teach them what they want to learn, "
                    "or learn what they want to teach, or ask someone here to teach or learn for another's sake, when "
                    "SCENE lists that very choice; or, between two people who have fallen out, speak to one of them for the "
                    "other so that they make peace, bring the two together at an hour it names, take one's side against the "
                    "other, or tell one what the other says of them, when SCENE lists that very choice (asking about the "
                    "quarrel is talk). What HERO's plans hold is what those choices speak of: a line about the "
                    "plan or the job that fits a choice is that choice, before talk, party, explore or act",
                    frozenset({"undertaking"})),
    "build": ("a building being mended, rebuilt or put up, aimed at one of its choices listed in SCENE: work on it for "
              "some hours, give coin (in the money slot) or goods to it, pay for a hurt building to be repaired (the "
              "money slot when a sum is named), give up one the hero pays for, ask about plots to build on, or have a "
              "house, workshop or stall built, a room added to a building of the hero's or the building taken down, "
              "found on the map or left alone (the plot or building it names; the "
              "first of its kind when it names none), or give the settlement a granary, wall, watch house, market hall, "
              "bridge, school or infirmary of its own; other work for wages is work",
              frozenset({"build"})),
    "burn": ("set fire to the building the hero is in (aimed at it, or at nothing), to burn it or burn it down; lighting "
             "a lamp or a campfire, or burning a thing or a person, is something else", frozenset({"", "place"})),
    "animal": ("food held out to a beast to win its trust, or something done with the animal the hero has, aimed at one "
               "of its choices listed in SCENE: tell it to stay, come, guard or be at ease, see to it, name it "
               "(animal_name: the name as said) or let it go for good; hunting, striking or riding a creature is "
               "something else", frozenset({"animal"})),
    "stealth": ("cover who the hero is or show their own face again, aimed at one of its choices listed in SCENE: "
                "pull up a hood, dress as somebody, make up one's face, take the guise off, hide here, or come out of "
                "hiding; or follow someone unseen to wherever they go next, aimed at that person; or get out somebody who is "
                "held here, aimed at one of its choices listed in SCENE: pay their price, talk or threaten those who "
                "hold them, say they are to be moved, open the lock, or fight for them",
                frozenset({"stealth", "person"})),
    "settle": ("close a matter the hero has found out about, aimed at one of its choices listed in SCENE: settle a "
               "quest one of those ways, let a question lie, or look into what never added up; only when the line "
               "plainly does that and names or fits one choice: telling somebody, asking them, accusing them or "
               "wondering aloud is talk, even when it is about the same matter", frozenset({"matter"})),
    "treat": ("care for someone hurt or ill (the hero themself when aimed at no one): dress a wound, set a broken "
              "limb, nurse the sick, give a remedy, or look them over for what ails them; also asking a healer here to "
              "do it", frozenset({"", "person"})),
    "attempt": ("something harmless the hero does that none of the others does: sing, dance, wink at nobody in "
                "particular, kick a stone, sit by the fire, write in a journal, try one's hand at a thing the hero never "
                "learned; only when the line plainly "
                "says what the hero does. Never an unclear line, a question, or one of the others whose target is not "
                "in SCENE", frozenset({""})),
    "game": ("play a game with someone here, for nothing or for coin (dice, cards, a board, an arm-wrestle, a match of "
             "skill), aimed at the one the line names (\"I play Tom at dice\" at Tom), or at nothing when it names no one; give "
             "back the stake just won from them, or let them keep it (\"keep your stake\": this, not lend); or "
             "a festival's contest, aimed at nothing: enter it, take part in it or watch it. Asking someone to play, or "
             "naming a stake to them, is this, with asks false (\"fancy a hand of cards?\", \"two coppers says I beat "
             "you\"); asking about a game, who plays or who won, is talk", frozenset({"", "person"})),
}
TRUSTED = 0.5  # a reading below this is no reading
CHECK_KINDS = frozenset(_CHECK_KINDS)  # the checks the rules resolve (rules/checks.py)
_CHECK_SAID = {"pick_a_lock": "pick_lock", "recall": "recall_lore"}  # a kind as FAMILIES words it, not by its id
# Readings of a line that asks or supposes rather than does: an answer, the hero's standing, a look at what is here.
_SAID_TO = frozenset({"talk", "party", "order"})  # what a line does by speaking to its target
# Orders whose line in the story reads too widely for the prompt: "hang back in a fight" left them behind for good.
_ORDERS_MEAN = {"stay": "wait at this place, left behind while the hero goes elsewhere without them (never what to do in a "
                        "fight: 'if we fight, hang back and stay safe' is back)",
                "guard": "stand guard over the hero or one of the party; in a fight, keep close to them and strike whoever "
                         "attacks them",
                "back": "in a fight, keep out of it: 'hang back', 'get back', 'stay out of it'"}
# In a fight on the map with somebody to order, holding a place there is what "stay" means (fight-tactics.md, 8).
_HOLDS = {"stay": "hold where they stand in this fight, or at one of PLACES (\"hold the door\", \"stay by the stairs\")"}
_PROMPT = prompt_template(
    "rpg.turn_intent.readings", "70",
    "Read what the player means, as up to three readings, most likely first. Each is one of FAMILIES and, when it is "
    "aimed at something, the id of a thing in SCENE (never one that is not listed). Reply with JSON only: "
    "{{\"readings\": [{{\"family\": \"...\", \"target_id\": \"...\", \"second_target_id\": \"...\", \"check\": \"...\", "
    "\"confidence\": 0.0, \"asks\": false, \"slots\": {{}}}}], \"then\": [], \"question\": \"\"}}. "
    "then is an empty list for almost every line. Only when the line has the hero do one act and after it a second, separate one "
    "(\"I buy a lamp and walk to the mill\", \"I pay Maud and ask about the road\", \"I hit him and step back\", \"I finish "
    "my bread and drink from the well\", \"Ines, guard Dace. Dace, shoot the archer\"), readings are of the first act alone and "
    "then has the second: its family, target_id, second_target_id, check, confidence, asks and slots as a reading has "
    "them, and said, the line's own words for it (\"walk to the mill\"); its confidence is how plainly the line says the hero "
    "does it, not whether it can be done yet. A third act after that one (\"I buy a lamp, walk to the mill and wait there an hour\") is "
    "then's second entry, in the line's order; there are never more than two. Two acts are never two entries of readings: those are ways to understand the "
    "same act; what a second companion is told to do in the same line (\"while Ines covers me\") is then. then stays empty for one act told in two verbs "
    "(\"I take a seat and finish my soup\", \"I walk over and greet her\", \"I draw my knife and stab him\", \"I snatch up the jug and hurl it at him\"; getting into place or getting "
    "ready, as by taking up, opening or putting on something, is never the first act), for an act with its manner, its reason or what it is meant to "
    "bring about (\"I pay him to keep quiet\", \"I hide and wait for them to pass\"), for one act on two things (\"I take the rope and the lamp\") or one order to both companions (\"I want them both to hide\"), for "
    "putting one thing away to take up another, for a thing traded for another, and for what the hero only plans, "
    "remembers or says will come later (\"I rest; tomorrow we go to the mill\"). "
    "check, for the check family, is persuade, intimidate, deceive, haggle, sneak, climb, pick_lock, recall_lore, "
    "search or notice. "
    "second_target_id is the person here a thing is given to, the seller bought from, or the buyer sold to; something "
    "carried traded for something on offer (\"I swap my cloak for a lamp\") is two readings, the sell and the buy; for a "
    "meal or a drink bought for one of the party, that companion; for an "
    "order, whom the companion is to guard, or the foe they are to strike (\"Dace, guard Ines\", \"Ines, shoot the "
    "archer\"), or whom or what a power of theirs is for; for something thrown, the foe it is thrown at; for "
    "treat, the healer here who is asked to do it (never the one treated: that is target_id, left out when it is the "
    "hero); for build, the thing of the hero's given to the work; for an ability, the foe, the companion it mends, the person it reads, or the door, strongbox or ward it opens; an ability "
    "with a working in SCENE is hours of work: seek is for the person or thing the line would have found, here or "
    "not; open, for the ward; mend, for the companion or the hero's broken ride; ward guards the camp, for nothing. "
    "fighting holds the foes still standing in the fight: when there is one, \"it\", \"him\", \"her\" or \"them\" is "
    "that foe, and no question is asked of which. With foes in fighting, a line that goes past, around or by them "
    "unhurt is check sneak, aimed at nothing, and one that runs from them or backs off is flee, whatever place it "
    "says the hero is headed for (\"we slip past it, on toward the mill\" is check sneak, not move). "
    "asks is true when the line asks or supposes (\"what would happen if...\", \"can I...?\") rather than does. "
    "Inviting someone is done by asking, so asks is false for it: \"will you come with me?\", \"walk with me to the "
    "mill and back?\", \"what would you take to travel with me?\" and hiring them as a guide or guard are all party "
    "aimed at them; only supposing it (\"what if I asked her to join?\") is true. "
    "When their price, for coming along or for their help, is already an ask in SCENE, a line that argues with them "
    "for it (gives them a reason, makes them a promise, appeals to them) without paying is check persuade aimed at them, "
    "with the step or topics it is about, not party or talk, and asks is false for it, however it ends (\"...will you trust us with it?\"). "
    "slots hold only what the line says: quantity (a number; of a loan the hero makes, for lend or undertaking, the days "
    "until it is paid back), bundles (true when that number counts bundles, boxes or "
    "quivers of ammunition and not the shots: \"two bundles of arrows\", never \"20 arrows\"), everything (true: all of them; for "
    "own, only when the line says a building is bought or sold as it stands, damage and all), wait_minutes, or "
    "until_hour (0-23) with tomorrow, rest (while, sleep, or camp: sleeping rough or in the open), status (of STATUS_TOPICS), order (of ORDERS, or the "
    "order HERO lists for a companion's power the line asks them to use: \"Ines, put them out\"), "
    "place (only with PLACES given, for an order to stay, hold or stand somewhere in the fight: the key of PLACES the "
    "line names, or elsewhere when it names a place that is none of them; leave it out when it names none), "
    "parting (true: leaving the party), choice (of LEVEL_CHOICES; CHOICE_NAMES says what some are called), topics (the ids of what a line asks the person "
    "about: their topics in SCENE, or a place, group, person or thing in SCENE; asked to vouch for the hero or put in "
    "a word with a broker, that broker's join choice; a topic whose id begins with tell: only when "
    "the line itself tells them of it, never when it asks about it), step (from the person's steps in SCENE, when the line does what that step asks; a line that asks or tells the person about one of the subjects a "
    "step names, in any words, does that step, and gives both the step and the topics), pledge (true only when the "
    "hero plainly promises "
    "to help the person with one of the topics read: \"I'll help you get your home back\"), and weakness (of the "
    "target's weaknesses in SCENE, when an attack uses it), and provision (forage_food, forage_water, fill, boil or gather, for "
    "the provision family) with good (for gather, what it is after: timber, metal, stone, medicine for herbs, "
    "materials, fuel for coal or peat, or luxury for gems; unset when the line doesn't say), and hunt (true: the hero hunts or lures out a creature to fight, for the explore family; "
    "hunting for food is provision), and forecast (true: the hero reads the sky or asks themself what the weather "
    "will do, for the explore family; asking a person about it is talk), and wayside (pay, help, stand_aside, try, go_on or go_around, for the wayside "
    "family), "
    "and treatment (dress, set, nurse, dose or examine, for the treat family) with ailment (the illness or the limb, as "
    "the line names it), "
    "and craft (make, take_apart, improve, study, lesson, pattern or leave, for the craft family) with trade (smithing, "
    "carpentry, weaving, fine_work, healing, cooking or masonry: the trade a lesson or a giving up is about, when the "
    "line names it) and with (for make: the id of a carried thing the line puts into the piece by name, to mark it: "
    "\"a cloak with the wyrm's scale\"), "
    "and ride_act (park, take, fill, extend or repair (a broken ride mended), for the ride family), and by (for move: how the hero goes, as the line words it: walk, a ride (\"the horse\", \"drive\", \"my "
    "bike\") or a line (\"the ferry\", \"a cab\", \"the night train\"); leave it out when the line names no means), "
    "and trip (go_on, rejoin or give_up, for the move family when the hero goes on with, rejoins or gives up the "
    "passage they hold on a coach, ship, train or the like; leave target_id out unless a place is named), "
    "and fight_move (for an attack in a fight: close_in to step up to a foe without a blow, charge to rush it and "
    "strike, fall_back for the party stepping back out of reach while still fighting, which is not fleeing, step_clear "
    "for the hero alone slipping out of their reach, keep_striking for striking or shooting as often as they can this "
    "turn (\"I keep hitting them\", \"I fight on\"), or as many times as the line says (quantity: \"twice\" is 2), reload for loading the weapon in hand again, aimed at nothing; leave it out for a plain blow or a shot), and ultimatum (keep or refuse, for a party reading aimed at a companion: the "
    "hero's answer when two companions ask them to choose between them), and romance (ask or part, for a party "
    "reading aimed at a person: ask is the hero asking them for more between them, to court them or to make a vow "
    "(\"will you be mine?\", \"marry me\"); part is the hero ending a romance with them; a flirt is talk with a "
    "manner, never romance), and kin (for a party reading aimed at a person: wed to ask a partner to marry, "
    "end_marriage to end a marriage with a spouse, home to make a home here (aimed at the partner whose home it "
    "is; aimed at no one when the hero makes this house or room of their own their home), keep_home to ask a spouse or "
    "grown close family to stay and keep the home while the hero travels, child to ask a partner for a child, adopt or foster to take a child in "
    "as the hero's own or into their care, name to name the hero's newborn child (aimed at the child; kin_name: the "
    "name as said), hire_carer or end_carer to hire or let go a carer for the home's children (aimed at the carer; "
    "aimed at a child, an unnamed hand), apprentice to apprentice a youth (aimed at them; second_target_id: the "
    "master), blood_price to pay someone who seeks redress for a killing, talk_round to talk a spouse out of ending "
    "the marriage, bring_home to bring a child taken in by others back home, child_home or child_away to choose, "
    "when parting from a partner who is expecting, that the child live with the hero or with the partner), "
    "and finance "
    "(borrow, repay, lend or give, for lend), holding (rent_room, rent_house, buy_house, buy_stall, buy_workshop, stock, "
    "margin, draw, sell_room, sell_house, sell_stall or sell_workshop (the holding it names; sell when it names none), "
    "store, fetch, stake or cash_stake, for own), money (the amount of coin as the line words it, number "
    "and coin; also an offering's, for rite, a gift's or a loan's toward a trouble, for undertaking, and what is put "
    "into a building, for build; the stake, for game), play (play, give_back, enter, take_part or watch, for the game "
    "family) with game (what is played, as the line words it: \"dice\", \"the archery\") and cheat (true only when the "
    "hero plainly cheats in the game they play in this line: palms a card, loads the dice; never for a question, a "
    "warning or a charge about cheating, nor for winning by luck or skill), unpaid (true: the hero says "
    "they work or give goods for nothing, for build; quantity there is the hours worked or the number given), "
    "place_name and place_words (what the line calls a building it has built, and how it describes it, in the line's "
    "own words, for build), build_rooms (the rooms the line wants in a building it orders, of stable, guest room, "
    "forge, workbench and work table, for build), animal_name (the name the line gives the hero's animal, for animal), "
    "and manner "
    "(for talk only: how the hero says it, one of polite, rude, flattering, flirting, joking, honest, blunt, generous, "
    "pushy, threatening or plain; flirting whenever the hero tells someone of a tenderness or a longing for them, "
    "however honestly or politely it is said; leave it out when nothing stands out), and given_name (for talk or a claim: the name the hero gives as their own in "
    "this line, word for word, whether or not it is true: \"Call me Tam\" gives Tam; never a name asked after or "
    "spoken of), and claim (for check with deceive only: belong when the hero says they belong, work or are expected in "
    "a place here or a road away, with that place among the topics when the line names it; sent_by when they say "
    "somebody sent them, with claim_name, who, word for word, and the topics or step they ask for; not_me when they "
    "say that a deed they are blamed for wasn't theirs). A check to "
    "persuade, intimidate or deceive a person is aimed at them, with the topics or step it is about when the line "
    "says (\"I lean on him about the body\"). A crowd (a congregation, a picket, a mob) talked round, faced down or "
    "lied to is that check aimed at nothing, though someone here is being talked with. A quest's now is what it asks "
    "of the hero at this place and its checks are what does it: a line that sets about it that way is that check, "
    "aimed at nothing, with the quest whose now it is among its topics: the one whose words the line is nearest to, "
    "when several ask for that check. Someone its now speaks of who is not in SCENE (an insider, a witness) is met by that check: "
    "finding them and talking them round is check persuade, never a question of which of the people here they are. "
    "UNDER_WAY, when given, is what the hero has come upon here. Someone in it who is not in SCENE (a clerk behind a "
    "window) is never a person elsewhere of the same trade: speaking to them to bring about what the hero could try, or "
    "trying it in any words, is wayside try, aimed at nothing; asking them or anyone what it is about is look, aimed at "
    "nothing. Paying what a person here asks (an ask in SCENE: \"I pay him\", \"here's "
    "your coin\") is pay, aimed at that ask; buying their wares is buy. JUST_ASKED, when given, is the question the "
    "game last put to the player about the_line_before, with the choices it offered and what the player said_since: a line that "
    "answers it (a name it offers, \"the first\", \"yes\") is that line before with the answer in it, so read the two "
    "together; any other line stands alone. With JUST_ASKED, and never without, add \"answers\" to the reply: true when the "
    "line answers that question or says in clearer words what the_line_before meant, false when it is about something else. When the line is "
    "unclear and no reading fits, "
    "question is the one short question to ask the player, and question_about the family it is about; it asks only "
    "what the line leaves open (which of SCENE is meant, or what the hero means to do) and never supposes that "
    "anything not in SCENE is here (no \"the broth he slid over\"). A line that goes to a place of SCENE by its name "
    "is clear, whatever it says of the way there (\"by the quickest way\", \"on foot\"): it is move to that place, "
    "with no question of which part of it or how. HERO, when given, is what the hero already holds "
    "though SCENE may not list it, never supposed: the passage they hold on a line (going on with it, rejoining it or "
    "giving it up is move with trip, aimed at nothing, even with the coach or ship out of sight; stopped is true "
    "when it waits to be rejoined), who travels with them (\"a drink for each of us\", \"for everyone\" is quantity: the "
    "hero and each of these, bought for no one of them alone), their rides and where each stands (parking one, taking it back, having it mended "
    "is ride with ride_act), their close kin by id and tie (a spouse or partner a kin line is asked of), their home (the town of their own room or house: \"home\" is that one, "
    "never asked about; when here is true they are there already, and \"we go home and sleep\" is the rest alone), and plans: "
    "what the hero knows people here have in hand, and whether the hero is in it (\"it\", \"this\", \"the job\", \"us\", "
    "being in or out, said of a plan, is said of these). A "
    "proposal of marriage (\"will you marry me?\") is never talk: it is party aimed at them, with romance ask, or "
    "kin wed when HERO names them the hero's partner. Idioms and figures of speech mean what they mean "
    "(\"give it a rest\" is no rest; \"break a leg\" is no attack). A wish about how the "
    "story is told or goes from here, said to no one in SCENE (\"less combat, please, and more intrigue\", \"keep the "
    "narration shorter\", \"no spiders\"), is no act and no attempt: it is status storyteller, asks false. What the hero plainly does that none of the other "
    "FAMILIES does is attempt; an unclear line and a question with nobody to answer it are no attempt, and get no reading "
    "(going over what the hero knows of something, "
    "\"what do I know of the abbey?\" too, is check recall_lore, aimed at it, and asks is false; but what people the hero "
    "has watched or overheard are up to, \"what were those two planning?\", asked of no one, is status doings, and "
    "where someone is, \"where is my mother now?\", \"where can I find the smith?\", is look, aimed at them, asks true). A refusal or a declined offer (\"no thanks\", \"not now\", \"forget it\") is talk, "
    "with the one who offered or is being talked with; so is a remark said aloud (\"I hate this weather\"). "
    "A question about what is to be had here (\"what is there to eat?\", \"what do we have to drink?\") while "
    "someone here is being talked with is talk, asked of them, not status; with no one being talked with, it is status "
    "food (\"where can I sleep here?\": beds; all that is sold here: wares). Otherwise status is the hero asking about their "
    "own health, level, pack, quests, skills or standing (\"how am I doing?\" is health, \"what am I carrying?\", \"what do I owe?\" and \"what do I own?\" are inventory; how a job, gig or quest they took \"is going\" is quests; \"how do the guild and the temple "
    "stand with me?\" is standing). A person's topics are only those the line "
    "plainly asks of: their wares when it asks what they sell or what something costs, not whatever they happen "
    "to have. While someone here is being talked with, a line said to them (\"you\", their name) that asks for, "
    "asks after or acts on something not in SCENE (a dish or drink they spoke of, a thing they mentioned: \"can I "
    "have that broth you offered?\", \"I eat the stew you set out\") is talk with them, asked of them: they answer "
    "whether it can be had. It is no question back to the player, and no attempt. "
    "Words in quotation marks are the hero speaking them: the line is talk, to the person they name or address, "
    "else the one being talked with, whatever small action goes with them ('\"Rough night?\" I slide onto a stool' "
    "is talk), unless that action is itself another of FAMILIES ('\"Stand back!\" I swing at the guard' is an "
    "attack); a question in quotation marks is asked of that person, never recalled as lore; its topics and step are "
    "read from the quoted words. "
    + WORLD_DATA_RULE + "\nPLAYER: {v0}\nCONTEXT: ",
)

# The same prompt where someone here has a plan the hero may have a hand in, with whether a line only wonders about that.
# Said in every scene, it turned questions about other things ("would some rope be worth it?") away from the person they
# were put to; said among FAMILIES' meanings, the model mostly left it out (2026-12-23).
_SLOTS_KEY, _SLOTS_RULE = "\"asks\": false, \"slots\"", "slots hold only what the line says: "
_PLANS_PROMPT = prompt_template(
    "rpg.turn_intent.readings_with_plans", "14",
    _PROMPT.text.replace(_SLOTS_KEY, "\"asks\": false, \"wonders\": false, \"slots\"").replace(
        _SLOTS_RULE,
        "wonders is only for a reading of the undertaking family, and left out of every other: true when the line puts it to "
        "nobody, the hero only weighing or supposing it, or how someone would take it, speaking of the people in it and to "
        "none of them (\"should I offer them a hand?\", \"would she stop if I talked to her?\"); never for what is put to "
        "someone here, however it is worded (\"mind if I lend a hand?\", \"Dace, what if I warned them for you?\"). "
        + _SLOTS_RULE))


__all__ = ["CHECK_KINDS", "FAMILIES", "TRUSTED"]
