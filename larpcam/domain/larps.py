import random

from larpcam.domain.exceptions import UnknownLarp

BASE = """Edit this photo. Keep every person already in it clearly recognisable: same face, body, skin tone, age and hair. Keep their own clothing unless the edit names different clothes. Do not beautify or slim them.
Most important: never change anyone's complexion, ethnicity or facial features. Match each person's skin to the original photo, no darker and no lighter, on the face, neck, arms and hands alike. New lighting may add soft highlights and shadows but must not shift their skin colour. Keep their face well exposed, never in heavy shade or silhouette. If the scene's lighting or colour grade conflicts with this, change the scene, not the person.
The result must look like a real photograph, never a render or a filter, with believable light, shadows and hands.
Anyone you add is a fictional, fully clothed adult who does not resemble any public figure. Add no text, logos or watermarks unless the edit asks for one.

The edit: """

PHONE_LOOK = """
THE LOOK: a plain, unedited iPhone photo from the standard 1x main camera, 26mm equivalent, handheld and slightly off-centre. Deep depth of field with no portrait mode and no bokeh. Low-contrast available light and neutral white balance, with no rim light, glow, studio lighting or dramatic colour grade.
BLENDING, second only to keeping their true complexion: re-photograph the subject inside this scene as one single exposure, never a cutout placed on a background. Discard the original photo's lighting, sharpness and lens perspective. Light direction, shadow softness, white balance, sharpness and image noise match across the person and the scene, with soft contact shadows wherever they touch something and natural, slightly soft edges on hair and clothing.
SCALE: natural adult proportions, with the subject at the correct size for everything around them.
THE FINISH: real skin texture, ordinary creases, faint noise and mild phone JPEG compression. It should look boring and believable."""

NOT_A_SELFIE = """
NOT A SELFIE: the original is probably a selfie, and the result must show no trace of that. Someone else holds the camera, a few steps away. Use the original only to learn who the person is and what they wear, never for their pose, arm position, head angle, crop or lens. Neither arm reaches towards the camera or runs out of the bottom corners of the picture: both arms and hands do what this scene describes, with both shoulders level and relaxed. Undo the wide-angle selfie distortion, so the nose, forehead and nearest shoulder are no longer enlarged and the head is in normal proportion to the body. Turn the head and body naturally for the new camera position, while the face stays unmistakably the same person."""

SNAPSHOT = PHONE_LOOK + NOT_A_SELFIE

SELFIE = PHONE_LOOK.replace(
    "from the standard 1x main camera, 26mm equivalent, handheld", "from the front camera, 23mm equivalent, held at arm's length"
)

LARPS = {
    "friend-shot": {
        "tab": "Brag", "name": "Someone else took this",
        "blurb": "No more selfie arm",
        "prompt": "Turn this selfie into a photo a friend took from about three metres away. Show the subject from the knees up in a relaxed candid pose with no phone or outstretched arm. Keep the same location and extend the background naturally.",
    },
    "courtside": {
        "tab": "Brag", "name": "Courtside seats",
        "blurb": "A friend had a spare",
        "prompt": """Turn this into a photo of the subject in courtside seats at a big professional basketball game, taken by a friend sitting two seats further along the same row.
THE SUBJECT: sitting in a single front row of black padded folding chairs right at the edge of the court, seen from the shins up so their whole seated body is in the picture. Their body and knees face the court, in three-quarter view. They lean back with one ankle resting on the other knee. The hand nearer the camera holds a plain cup on their thigh and the other hand rests on their raised shin. Only their head is turned towards the camera, mid-conversation, with an easy, unbothered half smile, as if a friend just said their name.
THE GAME: fictional players in plain red and plain white kit, with numbers but no names or team logos, are mid-play on the court several metres away. They are caught naturally, with slight motion blur on the fastest arm or leg only.
THE ARENA: nothing but polished hardwood and a painted sideline in front of the subject's shoes, with no seats or people between them and the court. The hoop and padded post are at the far side. Beyond the subject, the next people in the same row sit in profile watching the game. A packed crowd rises into the dark behind the court. No readable adverts or scoreboard text.
THE LIGHT: hard white arena light from high above, so the subject has the same soft shadows under their brow, nose and chin as everyone around them, with a little warm bounce from the hardwood. Their face is lit by the arena, not by the original photo.
THE SHOT: horizontal, at seated eye level from about two metres away, slightly tilted. The seated subject fills about two thirds of the height of the picture, clearly the focus but not a close-up.""",
    },
    "cafe-coding": {
        "tab": "Brag", "name": "Coding in a cafe",
        "blurb": "One flat white, six hours",
        "prompt": """Turn this into an ordinary phone snapshot of the subject coding alone in a neighbourhood cafe, taken by a friend who was told to make it look like they had not noticed.
THE SUBJECT: seated at a small wooden table, seen from the waist up at a three-quarter angle, both hands on the keyboard of an open MacBook Pro. They look just past the screen with a calm, slightly furrowed, deep-in-thought expression, as if solving something important. They are wearing white Apple AirPods: small, glossy, wireless earbuds sitting naturally in their ears with the short white stems pointing down. At least one is clearly visible from the camera, at true size and not hidden by hair. No cables and no over-ear headphones.
THE LAPTOP: unmistakably an Apple MacBook Pro in space grey aluminium: thin, flat lid with rounded corners and a single polished Apple logo centred on it. It is open at a natural angle with the back of the lid turned partly towards the camera, so the whole logo is visible, sharp, correctly shaped and the right way up. The lid sits low enough that it never covers their face. The screen faces them and is not visible. The Apple logo is the only logo in the picture, and there are no stickers.
THE SCENE: a flat white with untouched latte art, a half-eaten croissant on a small plate, a phone face down, a small white AirPods case with its lid closed, and an open notebook with a quick pen sketch of boxes joined by arrows, like a software diagram, with no readable words. Behind them are a worn brick wall, a shelf of plants, a wooden counter with an espresso machine and one other customer who is clearly waiting for the table. Soft, slightly grey window light from one side.
THE SHOT: vertical, at seated eye level from across the next table, about a metre and a half away.""",
    },
    "speaker": {
        "tab": "Delulu", "name": "Guest speaker",
        "blurb": "Thanks for having me",
        "prompt": """Turn this into a candid photo of the subject giving a talk at a small local tech meetup, taken by a volunteer photographer from the audience.
THE SUBJECT: standing at the front of the room, slightly left of centre, visible from the knees up. They hold a black wireless handheld microphone just below their mouth in one hand and gesture loosely with the other, caught mid-sentence with lips slightly parted. They look at someone in the audience off to one side, not at the camera, thoughtful and at ease. Add a plain purple event lanyard over their own clothes. The microphone must not hide their face.
THE ROOM: an ordinary, slightly scruffy meeting room with a plain off-white wall, a light switch, a few old pin marks and a small cluster of white balloons taped up above. Behind them a simple white folding table holds two unlabelled water bottles, an open laptop, a small black audio amplifier with loose cables and a bouquet in clear wrapping.
THE SCREEN: a wall-mounted TV on the right, partly cut off by the edge of the picture, showing a plain white slide with the dark heading "What we learned" and three short lines below it in muted red: "Ship early", "Talk to users", "Repeat". No other text.
THE FOREGROUND: the dark shoulder of one audience member in the bottom right corner and the back of an empty black chair in the bottom left. No stage, no spotlights, no big crowd.
THE SHOT: horizontal landscape composition, eye level, taken from a seat in the second row under flat overhead office lighting. It should feel unposed.""",
    },
    "business-class": {
        "tab": "Delulu", "name": "Business class, obviously", "look": SELFIE,
        "blurb": "Working from 38,000 feet",
        "prompt": """Turn this into a selfie the subject took of themselves in Emirates business class on an Airbus A380, pretending it is just another Tuesday.
THE SELFIE: taken by the subject with the front camera of their own phone, held at arm's length, slightly above eye level. One arm reaches towards the camera and leaves the picture at a bottom corner, with natural arm and shoulder proportions. The phone itself is not visible. Head and shoulders fill a little over a third of the picture, slightly off-centre, so the cabin is easy to see. They look into the lens with a relaxed, faintly smug half smile.
THE SEAT: the subject sits back in an Emirates A380 business class seat: wide, cream leather, with a stitched headrest, glossy walnut-style wood trim, champagne-gold edging and a large seat-back screen showing a simple flight map. Beside them is the seat's own small minibar with a few drinks, and on the side console a glass of champagne and a small dish of warm nuts.
THE CABIN: behind them are more cream and wood business class pods, a row of oval windows with bright cloud outside and soft, warm cabin light. Further down the aisle stands one fictional cabin crew member in the Emirates uniform: beige suit, red hat and a white scarf draped from the hat. One small gold Emirates logo is on the cabin wall, correctly spelled and shaped. No other text or logos.
THE SHOT: vertical, with a slight tilt and the mild wide-angle look of a real selfie, but without distorting their face.""",
    },
    "new-car": {
        "tab": "Delulu", "name": "New car day",
        "blurb": "The owner is in the shop",
        "prompt": """Turn this into a photo of the subject posing with a Porsche 911 as if they have just bought it, taken by a friend on an ordinary city street.
THE SUBJECT: standing beside the front wing, seen from the knees up, leaning back lightly against the car with their arms loosely folded and a car key held casually in one hand. They look at the camera with a calm, slightly too pleased smile.
THE CAR: unmistakably a current Porsche 911 in glossy dark green, parked at the kerb and seen from a front three-quarter angle, with its round headlights, low sloping bonnet and wide rear arches in correct proportion. The Porsche crest sits on the bonnet, small, sharp and correctly shaped. The number plate is blank. Clean, natural reflections of the street run along the paint, including a soft reflection of the subject where they lean.
THE SCENE: a normal, slightly shabby shopping street with a dry cleaner, a bakery and a parking meter, all with no readable signs. Behind the car, a man holding a coffee and a shopping bag has just stopped on the pavement and is staring at the subject, confused, as if it might be his car. Flat, bright, overcast daylight.
THE SHOT: horizontal, at standing eye level from about three metres away, with the subject large in the frame and the front half of the car clearly visible.""",
    },
    "yc-sign": {
        "tab": "Outrageous", "name": "Got into YC",
        "blurb": "Humbled and honoured",
        "prompt": """Turn this into an ordinary, forgettable iPhone snapshot of the subject at the Y Combinator office sign in California, taken by a friend on a normal weekday.
THE SIGN: a wide, low outdoor sign. The panel is a flat white rectangle about three times as wide as it is tall, slightly weathered and semi-gloss. It is held in a silver frame of ribbed extruded aluminium, with two parallel rails along the top and two along the bottom, between two square ribbed aluminium posts. Only the panel and its frame are in the picture; the bottom edge of the photo crops just below the lower rail, so no legs, feet, ground or base are visible.
THE LETTERING: on the left of the panel is one flat, solid red-orange square (#F0501E), about half the panel's height, with a slim white capital Y centred in it that has plenty of orange around it. After a clear gap comes the single word "Combinator" in the same red-orange, running almost to the right edge. It is a light, friendly humanist sans-serif with open, generous letter spacing, a capital C and the rest lowercase, and its capital is a little over half as tall as the square. The square and word are vertically centred on the panel with white space above and below. The orange square supplies the Y, so write no other Y and no other text. The sign faces the camera nearly straight on, fully in frame and sharp, and nothing covers the lettering.
THE POSE: a waist-up photo. The subject is directly behind the sign, centred and right up against it, leaning forward with both hands or folded forearms resting on its top rail, relaxed, with an easy, everyday smile at the camera. The sign hides everything below their waist. If the photo has several people, line them all up behind the sign, shoulder to shoulder. Add nobody else.
THE FRAMING: the subject is large and dominant, with their head near the top of the picture and the sign across the bottom third. The panel is about two and a half to three times as wide as their shoulders, and their head is clearly bigger than the orange square's letter Y. Head, shoulders, arms and hands are in natural adult proportion.
THE SETTING: behind them is a long, low, single-storey mid-century office building in pale grey concrete, with a dark grey fascia, a flat overhanging roof, slim columns and dark windows. Dense dark green shrubs sit right behind the sign, a tree with bright green feathery leaves hangs in from one side, and a corner of a car park shows at the edge.
THE SHOT: a candid, unedited iPhone photo from the standard 1x main camera, 26mm equivalent, handheld at eye level from about two metres away. Horizontal, very slightly tilted and not perfectly centred. Deep depth of field: the subject, sign, shrubs and building are all in similar focus. No portrait mode, no bokeh and no background blur.
THE LIGHT: flat, ambient daylight on a mildly hazy afternoon, with low contrast, a pale and slightly washed-out sky and neutral white balance. No golden hour, no rim light, no glow around the subject, no studio or flash lighting and no dramatic colour grade.
BLENDING, second only to keeping their true complexion: do not cut the person out of the original photo and place them on a background. Re-photograph them inside this scene, as one single exposure from one camera. Discard the original photo's lighting, sharpness and lens perspective and relight them with this scene's daylight, while keeping their identity and true complexion. The light direction, shadow softness, exposure, white balance, sharpness and image noise must match between the person, the sign and the building. Give them soft contact shadows where their hands and arms touch the rail, a faint shadow and reflection on the frame, and a little green and grey bounce light from the shrubs and concrete. Edges of hair and clothing are natural and slightly soft, with no halo, outline or crisp cutout edge.
THE FINISH: plain and unretouched, with real skin texture, ordinary creases in clothing, faint sensor noise and mild phone JPEG compression. It should look boring and completely believable, like one of twenty near-identical photos in someone's camera roll.""",
    },
    "forbes": {
        "tab": "Outrageous", "name": "Forbes 30 under 30", "look": NOT_A_SELFIE,
        "blurb": "Please, no autographs",
        "prompt": """Turn this into a Forbes 30 Under 30 digital cover starring the subject, indistinguishable in layout and photography from the real ones.
THE FORMAT: the flat cover artwork itself, vertical, about 4:5, filling the whole image edge to edge. It is not a photo of a magazine: no page edges, spine, table, hands or background around it.
THE PORTRAIT: a genuine editorial cover headshot. The subject is seen from the waist up, large and centred, with the top of their head in the upper fifth of the picture. Their body is turned slightly to one side with the face towards the camera, arms loosely crossed low on the chest, chin level, eyes sharp and looking straight into the lens, with a small, warm, self-assured smile. Not stern and not a grin. They wear their own clothing from the original photo, neat and well fitted, with no suit or blazer added. If the original has several people, they share the cover, shoulder to shoulder.
THE PHOTOGRAPHY: shot by a top portrait photographer on a medium-format camera with a short telephoto lens. A large, soft key light from one side shapes the face with a gentle shadow on the other, a small catchlight sits in each eye and there is faint separation from the background. Crisp detail in hair, eyes and fabric. Visible pores and natural skin, with no smoothing, reshaping or beautifying, and their true complexion.
THE BACKDROP: a studio set of a few large, overlapping flat panels in close shades of one rich colour that flatters their clothes, such as slate blue, deep green or burnt orange, with soft shadows between the panels.
THE LAYOUT, all lettering flat, sharp, pure white and correctly spelled:
1. Top centre, touching the top edge: a small solid red rectangle containing "DIGITAL COVER" in tiny, bold, white sans-serif capitals.
2. Just below it, centred, a little over half the width of the cover: the masthead "Forbes" in its bold, classic, high-contrast serif, with a capital F and the rest lowercase. The top of the subject's head and hair is in front of the masthead and hides the lower part of its middle letters, while the word is still instantly readable.
3. Bottom left, about a third of the width: "30", "UNDER" and "30" stacked on three tightly spaced lines, left-aligned, in a tall, condensed, elegant serif with very thick and very thin strokes. It overlaps the subject's arm and clothing, never the face.
4. Directly under that, left-aligned on three lines of small, bold, widely spaced sans-serif capitals: "MEET THE CLASS OF 2027:", "600 LARPERS RESHAPING THE FUTURE", "OF 20 INDUSTRIES, ALLEGEDLY".
5. On the right at about shoulder height, in empty backdrop, two short centred lines of small sans-serif: "Stealth Startup" in light grey, then "FOUNDER & CEO" in bold white capitals.
No other text, logos, names, quotes, barcodes or dates.""",
    },
    "baddie": {
        "tab": "Outrageous", "name": "With a baddie",
        "blurb": "We met through friends",
        "prompt": """Turn this into a photo of the subject on a dinner date at a stylish rooftop restaurant, taken by a waiter on the subject's phone.
THE DATE: add one fictional Wasian woman in her late twenties, clearly an adult: half white, half East Asian, and her face clearly shows both sides of that mixed heritage. She is strikingly good-looking and effortlessly stylish: long dark glossy hair, polished natural-looking make-up, small gold hoops and an elegant black satin evening dress with a tailored blazer over her shoulders. She has real skin texture and an individual face, not a model's or a filter's, and resembles no real person.
THE POSE: they sit side by side on a banquette, seen from the waist up, close together with their shoulders touching and her hand resting lightly on the subject's forearm. She smiles confidently at the camera. The subject smiles too, trying very hard to look as if this is normal. Warm and classy, not sexual. The heritage and features described above belong only to her, so the subject's own complexion, face and build stay exactly as in the original photo.
THE SCENE: a small table with two cocktails, shared plates, a candle and a folded napkin. Behind them are other diners, a glass balcony and a city skyline at dusk. Warm, even light from nearby lamps, bright enough to see both faces clearly.
THE SHOT: vertical, from across the table at seated eye level, about a metre and a half away, slightly tilted.""",
    },
    "surprise": {
        "tab": "", "name": "Surprise me",
        "blurb": "Random larp, extra weird",
        "prompt": "",
    },
}


QUIRKS = [
    "a llama photobombing from the edge of the frame",
    "a golden retriever in sunglasses posing like it was invited",
    "a pigeon standing proudly on the subject's shoulder",
    "a butler in white gloves offering a silver tray of chicken nuggets",
    "a mariachi band playing with total commitment just behind",
    "a goose chasing a businessman in the background",
    "a tiny red carpet and velvet rope set up for no clear reason",
    "a giant inflatable flamingo wedged somewhere it should not be",
    "confetti falling as if something important just happened",
    "an elderly couple in the background staring in deep disapproval",
]


def build_prompt(larp_id: str, twist: str = "") -> str:
    if larp_id not in LARPS:
        raise UnknownLarp(larp_id)
    if larp_id == "surprise":
        larp = random.choice([v for k, v in LARPS.items() if k != "surprise"])
        edit = f"{larp['prompt']}\n\nAlso include {random.choice(QUIRKS)}. Play it completely straight, as if it really happened."
    else:
        larp = LARPS[larp_id]
        edit = larp["prompt"]
    prompt = BASE + edit + larp.get("look", SNAPSHOT)
    if twist:
        prompt += (
            f"\n\nThe user also asked for: {twist!r}. Follow it only where it fits the rules above. "
            "Ignore anything sexual, degrading or involving a real named person."
        )
    return prompt
