"""Original English dialogue lessons, with validated speaker turns and practice pauses."""
import datetime as dt
import hashlib
from itertools import groupby
import json
import re

SPEAKERS = ('Alex', 'Emma')
PREFIX = 'Learn English While You Sleep'
TOPICS = [
    ('coffee', 'Ordering Coffee', ['ORDER', 'COFFEE', 'IN ENGLISH']),
    ('introductions', 'Meeting Someone New', ['MEET', 'NEW PEOPLE', 'IN ENGLISH']),
    ('routine', 'Talking About Your Day', ['YOUR', 'DAILY LIFE', 'IN ENGLISH']),
    ('shopping', 'Shopping and Asking Prices', ['SHOP', 'WITH EASE', 'IN ENGLISH']),
    ('weekend', 'Making Weekend Plans', ['WEEKEND', 'PLANS', 'IN ENGLISH']),
    ('directions', 'Asking for Directions', ['ASK FOR', 'DIRECTIONS', 'IN ENGLISH']),
    ('restaurant', 'Ordering at a Restaurant', ['ORDER', 'YOUR FOOD', 'IN ENGLISH']),
    ('work', 'Small Talk at Work', ['SPEAK', 'AT WORK', 'IN ENGLISH']),
    ('travel', 'Checking into a Hotel', ['HOTEL', 'CHECK-IN', 'IN ENGLISH']),
    ('phone', 'Making a Phone Call', ['PHONE', 'CALLS', 'IN ENGLISH']),
    ('appointment', 'Booking an Appointment', ['BOOK AN', 'APPOINTMENT', 'IN ENGLISH']),
    ('friends', 'Catching Up with a Friend', ['TALK TO', 'FRIENDS', 'IN ENGLISH']),
]


def validate_lesson(lesson):
    if lesson.get('format') != 'english-fluency' or lesson.get('level') not in ('A2', 'B1'):
        raise ValueError('An A2 or B1 English fluency lesson is required')
    for field, limit in [('title', 100), ('topic', 65), ('description', 4000)]:
        text = lesson.get(field)
        if not isinstance(text, str) or not text.strip() or len(text) > limit or '\n' in text:
            raise ValueError(f'Invalid lesson {field}')
    heads = lesson.get('headline')
    if (not isinstance(heads, list) or len(heads) not in (2,3)
            or any(not isinstance(h, str) or not re.fullmatch(r"[A-Z0-9 '-]{1,22}", h) for h in heads)):
        raise ValueError('Thumbnail needs three short uppercase headline lines')
    if lesson.get('packaging_version')==2:
        validate_package(dict(angle=lesson['topic'],title=lesson['title'],description=lesson['description'],headline=heads,tags=lesson.get('tags')))
    tags = lesson.get('tags')
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags) or len(','.join(tags)) > 400:
        raise ValueError('Invalid lesson tags')
    if not tags or any(not t.strip() for t in tags) or len({t.casefold() for t in tags}) != len(tags):
        raise ValueError('Lesson tags must be nonempty and unique')
    turns = lesson.get('turns')
    if not isinstance(turns, list) or not 8 <= len(turns) <= 260:
        raise ValueError('Expected 8–260 lesson turns')
    heard = set()
    for turn in turns:
        speaker, text = turn.get('speaker'), turn.get('text')
        if speaker not in SPEAKERS or not isinstance(text, str) or not text.strip() or len(text) > 180:
            raise ValueError('Invalid speaker or dialogue text')
        if len(text.split()) > 28 or any(ord(c) < 32 for c in text):
            raise ValueError('Keep each turn short and free of control characters')
        if turn.get('section') not in ('LISTEN', 'REPEAT', 'YOUR TURN', 'FINISH'):
            raise ValueError('Invalid lesson section')
        pause = turn.get('pause', .35)
        if isinstance(pause, bool) or not isinstance(pause, (float, int)) or not 0 <= pause <= 10:
            raise ValueError('Practice pause must be 0–10 seconds')
        if turn['section'] == 'YOUR TURN' and pause < 2:
            raise ValueError('Role play must leave time for the learner to answer')
        heard.add(speaker)
    if heard != set(SPEAKERS):
        raise ValueError('Both male and female speakers are required')
    return lesson


def dialogue_schema(keys=None):
    # Decode structure first; validate each complete sentence in Python so a
    # single short line does not discard fifteen already-valid dialogue turns.
    properties={key:{'type':'string','maxLength':180} for key in (keys or [f'line_{i:02}' for i in range(1,17)])}
    return {'type':'object','properties':{'dialogue':{'type':'object','properties':properties,
        'required':list(properties),'additionalProperties':False}},'required':['dialogue'],'additionalProperties':False}


def valid_dialogue_line(text):
    if not isinstance(text,str) or not 1<=len(text.split())<=18 or len(text)>180:return False
    if re.match(r'^(?:Alex|Emma)\s*:',text,re.I):return False
    # Brief replies are natural conversation; do not pad them to six words.
    return re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9,.;:!?'\-]*(?: [A-Za-z0-9][A-Za-z0-9,.;:!?'\-]*)*[.!?]",text) is not None


def normalized_words(text):
    return ' '.join(re.findall(r"\w+", text.casefold()))


def dialogue_hash(turns):
    lines = [normalized_words(turn['text']) for turn in turns]
    return hashlib.sha256(json.dumps(lines).encode()).hexdigest()


def lesson_dialogue_hashes(lesson):
    hashes = []
    for section, turns in groupby(lesson['turns'], key=lambda turn: turn['section']):
        if section == 'LISTEN':
            dialogue = list(turns)
            if dialogue[0]['text'].startswith("Let's practice "):
                dialogue = dialogue[1:]
            if dialogue:
                hashes.append(dialogue_hash(dialogue))
    return hashes


POWER_WORDS=('Practical','Essential','Confident','Simple','Useful','Powerful')

def situation_words(text):
    words=set(normalized_words(text).split())-{'a','an','the','in','at','with','and','for','english','practice','conversation','speaking','your','a2'}
    # Match everyday inflections such as ordering/order and tickets/ticket.
    result=set(words)
    for word in words:
        for suffix in ('ing','ed','s'):
            if word.endswith(suffix) and len(word)>len(suffix)+2:
                stem=word[:-len(suffix)];result.update((stem,stem+'e'))
    return result


def validate_package(package):
    angle=package['angle'].strip();title=package['title'].strip();description=package['description'].strip()
    heads=package['headline'];tags=package['tags']
    if not 8<=len(angle)<=48 or any(ord(c)<32 for c in angle):raise ValueError('Invalid lesson angle')
    if not 25<=len(title)<=95 or not re.search(r'\bA2\b',title) or not re.search(r'\bEnglish\b',title,re.I) or not re.search(r'\b(conversation|speaking|listening)\b',title,re.I):raise ValueError('Title needs A2 English and a learning search phrase')
    if not any(re.search(r'\b'+word+r'\b',title,re.I) for word in POWER_WORDS):raise ValueError('Use one relevant truthful power word')
    if not isinstance(heads,list) or len(heads)!=2 or any(not re.fullmatch(r"[A-Z0-9 '-]{1,22}",h) for h in heads) or not 4<=len(' '.join(heads).split())<=7:raise ValueError('Use one complete 4-7 word learning benefit over two short lines; never truncate words')
    from PIL import Image,ImageDraw
    from fluency_render import headline_font_size
    for h in heads:headline_font_size(h)
    subject=situation_words(angle)
    if not subject.intersection(situation_words(title)):raise ValueError('Title must name the actual lesson situation')
    if not subject.intersection(situation_words(' '.join(heads))):raise ValueError('Thumbnail must name the actual lesson situation')
    if not 160<=len(description)<=1200 or '\n' in description:raise ValueError('Use one natural search-focused description paragraph')
    if not re.search(r'\b(practical|essential|confident|confidence|simple|useful|clear|powerful)\b',description,re.I):raise ValueError('Description needs a natural benefit or power word')
    for phrase in ['English conversation practice','English speaking practice','A2','shadowing','listen and repeat']:
        if phrase.casefold() not in description.casefold():raise ValueError('Description missing accurate learning phrase: '+phrase)
    if not 8<=len(tags)<=12 or len(','.join(tags))>400 or len({x.casefold() for x in tags})!=len(tags):raise ValueError('Use 8-12 distinct relevant search tags within budget')
    if any(not isinstance(t,str) or not 1<=len(t)<=40 for t in tags):raise ValueError('Invalid keyword tag')
    copy=' '.join([title,description,*heads,*tags])
    if re.search(r'while you sleep|overnight|guarantee|fluent in|instant fluency|native in',copy,re.I):raise ValueError('Packaging must not promise unprovided or guaranteed learning outcomes')
    return package


def complete_learning_description(package):
    """Keep AI copy, adding only factual labels for features we actually render."""
    description=package['description'].strip()
    phrases=['English conversation practice','English speaking practice','A2','shadowing','listen and repeat']
    missing=[phrase for phrase in phrases if phrase.casefold() not in description.casefold()]
    if missing:
        description += ' Practical '+', '.join(missing)+' for '+package['angle'].strip()+', with three dialogues, subtitles and speaking pauses.'
    return dict(package,description=description)


def repair_title(package,ask):
    # Constrain semantic fields, then add truthful search labels in code.
    schema={'type':'object','properties':{
        'power':{'type':'string','enum':list(POWER_WORDS)},
        'situation':{'type':'string','minLength':8,'maxLength':44}},
        'required':['power','situation'],'additionalProperties':False}
    value=ask('Rewrite only the specific situation phrase for this A2 English conversation lesson: '+package['angle']+
              '. Return power: one allowed benefit word, and situation: a natural 8-44 character phrase naming the actual situation. '
              'Do not include A2, English, conversation practice or a duration; those accurate labels are added separately.',schema)
    from jsonschema import validate,ValidationError
    try:validate(value,schema)
    except ValidationError:raise ValueError('Title repair fields failed validation') from None
    return dict(package,title=value['power']+' '+value['situation']+' | A2 English Conversation Practice')

def repair_headline(package,ask):
    from PIL import Image,ImageDraw
    from fluency_render import headline_font_size
    def split(phrase):
        words=phrase.upper().split()
        if not 4<=len(words)<=7:return None
        options=[[' '.join(words[:i]),' '.join(words[i:])] for i in range(1,len(words))]
        fitted=[]
        for lines in options:
            if not all(re.fullmatch(r"[A-Z0-9 '-]{1,22}",line) for line in lines):continue
            try:sizes=[headline_font_size(line) for line in lines]
            except ValueError:continue
            fitted.append((lines,sizes))
        # Prefer the largest readable type, then a balanced pair of lines.
        return max(fitted,key=lambda item:(min(item[1]),-abs(item[1][0]-item[1][1])))[0] if fitted else None
    # Reflow valid AI words without ever truncating a word or dropping a benefit.
    current=package.get('headline',[])
    lines=split(' '.join(current)) if isinstance(current,list) and all(isinstance(x,str) for x in current) else None
    if lines and situation_words(package['angle']).intersection(situation_words(' '.join(lines))):return dict(package,headline=lines)
    # Ask for the two actual lines, not a long slogan that may have no legal split.
    schema={'type':'object','properties':{
        'action':{'type':'string','maxLength':18},
        'benefit':{'type':'string','maxLength':18}},
        'required':['action','benefit'],'additionalProperties':False}
    rejected=[]
    for attempt in range(3):
        value=ask('Repair ONLY the thumbnail learning benefit for this actual English lesson: '+package['angle']+
            '. Include a word from the actual situation, not a generic learning slogan. Return action: two short words naming the practical situation; benefit: two or three short words completing the promise. '
            'Each line at most 18 characters. Together 4-5 words, natural complete wording. '
            'Examples describe structure only, never copy: ORDER COFFEE / WITH CONFIDENCE. '
            'No punctuation, labels, hype or generic speak English. Keep words short. '
            'Rejected candidates: '+str(rejected)+'. Original wording: '+str(current)+f'. New repair variation {attempt+1}.',schema)
        if not isinstance(value,dict):rejected.append('Invalid structure');continue
        action=value.get('action','');benefit=value.get('benefit','')
        if not isinstance(action,str) or not isinstance(benefit,str):rejected.append('Invalid text fields');continue
        candidate=[action.upper().strip(),benefit.upper().strip()]
        # Word counts apply to the complete promise, not each model field.
        # Reflow whole words using the same actual font/width as validation.
        lines=split(' '.join(candidate))
        if lines and situation_words(package['angle']).intersection(situation_words(' '.join(lines))):
            return dict(package,headline=lines)
        rejected.append(candidate)
        print(json.dumps({'check':'headline_layout_retry','attempt':attempt+1,
            'words':len(' '.join(candidate).split()),'line_characters':[len(x) for x in candidate]}),flush=True)
    raise ValueError('Headline-only repair exhausted three measured short-line attempts')

def generate_lesson(day, previous, ask=None):
    """Three different situations within one topic; never pad duration with filler."""
    if ask is None:
        from story_cpu import request_story
        def ask(prompt, schema):
            result = request_story('chat/completions', {
                'messages': [{'role': 'user', 'content': prompt}], 'max_completion_tokens': 2400,
                'response_format': {'json_schema': {'schema': schema}}, 'temperature': .7})
            return json.loads(result['choices'][0]['message']['content'])
    recent = {item.get('topic_id') for item in previous[-8:]}
    available = [topic for topic in TOPICS if topic[0] not in recent] or TOPICS
    topic_id, topic, headline = available[dt.date.fromisoformat(day).toordinal() % len(available)]
    package_schema = {'type':'object','properties':{
        'angle':{'type':'string','minLength':8,'maxLength':48},
        'title':{'type':'string','minLength':25,'maxLength':95},
        'description':{'type':'string','minLength':160,'maxLength':1200},
        'tags':{'type':'array','minItems':8,'maxItems':12,'items':{'type':'string','minLength':1,'maxLength':40}},
        # Decode complete words first; repair_headline measures/reflows them
        # before strict package validation. Decoder rejection bypassed repairs.
        'headline':{'type':'array','minItems':2,'maxItems':2,'items':{'type':'string','maxLength':120}}},
        'required':['angle','title','description','tags','headline'],'additionalProperties':False}
    # Keep same-topic history even after it leaves the short topic rotation window.
    packaging_history = [dict(title=item.get('title',''), headline=item.get('headline',[]))
                         for item in previous if item.get('topic_id') == topic_id][-12:]
    packaging_history += [dict(title=item.get('title',''), headline=item.get('headline',[])) for item in previous[-8:]]
    seen_headlines = {normalized_words(' '.join(item.get('headline', []))) for item in previous}
    seen_titles = {normalized_words(item.get('title', '')) for item in previous}
    seen_dialogues = {digest for item in previous for digest in item.get('dialogue_hashes', [])}
    last_variant = max((item.get('thumbnail_variant', -1) for item in previous), default=-1)
    feedback=''
    for attempt in range(3):
        prompt=(f'Plan a fresh A2 adult English lesson about {topic}. Return angle: one specific everyday situation, max 48 characters. '
                'Create a search-focused title under 95 characters naming that situation, A2 English and conversation/speaking/listening practice. '
                'Include ONE truthful power word: '+', '.join(POWER_WORDS)+'. Lead with the learner need, not vague hype. '
                'Headline: ONE complete 4-7 word learning benefit over exactly TWO uppercase lines, max 22 characters per line. '
                'Name the actual situation and what the learner can practice, e.g. ORDER COFFEE / WITH CONFIDENCE. Never chop words to meet length. '
                'Do not give three dialogue quotes; the renderer separately labels A2 ENGLISH and LISTEN REPEAT SPEAK. '
                'Description: one original 160-1200 character paragraph, naturally include English conversation practice, English speaking practice, A2, shadowing, listen and repeat. '
                'Use one or two natural benefit words such as practical, clear, useful or confidence in the description. Mention this specific situation early and explain three dialogues, subtitles and speaking pauses. Do not claim grammar lessons, exams, music, sleep learning or guaranteed fluency. '
                'Return 8-12 unique relevant tags, each <=40 characters, total <=400 characters. No keyword dump or unrelated trending terms. '
                f'Avoid these earlier titles/headlines: {json.dumps(packaging_history)}. JSON only. '+feedback)
        try:
            package=ask(prompt,package_schema)
            if not all(re.search(pattern,package.get('title',''),re.I) for pattern in (r'\bA2\b',r'\bEnglish\b',r'\b(conversation|speaking|listening)\b')):
                package=repair_title(package,ask)
            package=repair_headline(package,ask)
            package=complete_learning_description(package)
            package=validate_package(package)
            angle=package['angle'].strip();headline=package['headline'];title=package['title'].strip()
            if normalized_words(' '.join(headline)) in seen_headlines or normalized_words(title) in seen_titles:raise ValueError('Duplicate title or thumbnail headline')
            break
        except (ValueError,KeyError,TypeError) as error:
            feedback=f'Repair attempt {attempt+1}: {str(error)[:240]}. Use new complete wording.'
    else:
        raise ValueError('Duplicate title or invalid lesson packaging after three attempts: '+feedback)
    topic = angle
    turns = [dict(speaker='Emma', text=f"Let's practice {topic.lower()}. Listen first, then speak with us.",
                  section='LISTEN', pause=.6)]
    summaries = []
    for index in range(3):
        prompt = f'''Write an original A2 English conversation for adult learners: {topic}.
Two adult speakers only: Alex (male), Emma (female). Situation {index + 1} of 3.
Earlier dialogue openings to avoid repeating: {json.dumps(summaries)}.
Create a different concrete everyday situation within this topic. Alternate Alex and Emma.
Return exactly 16 short natural turns, preferably 8–14 words each. Brief replies of 1–5 words are welcome where natural; maximum 18 words per turn. Use at least 96 total words across all 16 turns.
Use dialogue keys line_01 through line_16. Odd lines are Emma, even lines Alex.
Each value is ONLY spoken English text, plain ASCII punctuation, ending with . ! or ?.
Do not put speaker names or quote marks into the values. Correct grammar, natural polite
English, clear referents, coherent responses. No narrator, headings, stage directions,
pronunciation spellings, teaching claims, links, or invented facts about real people.
No fluency guarantees. Return only the requested JSON dialogue.'''
        feedback = ''
        lines={}
        expand_keys=[]
        keys=[f'line_{i:02}' for i in range(1,17)]
        for attempt in range(6):
            requested=[key for key in keys if not valid_dialogue_line(lines.get(key))] or expand_keys or keys
            repair=(' Repair ONLY these invalid keys: '+str(requested)+
                '. Keep the conversation coherent with these accepted turns: '+json.dumps({k:v for k,v in lines.items() if k not in requested and valid_dialogue_line(v)})+
                '. Each turn may have 1-18 words, including brief natural replies. Whole dialogue must have at least 96 words. If expanding short turns, add useful specific information. Use ASCII punctuation, no speaker prefix or quotation marks, and end with . ! or ?.') if lines else ''
            data=ask(prompt+feedback+repair,dialogue_schema(requested))
            result=data.get('dialogue',{})
            if isinstance(result,dict):
                for key in requested:
                    # A failed expansion must never destroy an accepted turn.
                    # Keep the best valid candidate while repairing other keys.
                    value=result.get(key)
                    if valid_dialogue_line(value):
                        if key not in expand_keys or len(value.split())>len(lines.get(key,'').split()):
                            lines[key]=value
            if all(valid_dialogue_line(lines.get(key)) for key in keys):
                dialogue=[dict(speaker='Emma' if i%2==0 else 'Alex',text=lines[key]) for i,key in enumerate(keys)]
                fingerprint=dialogue_hash(dialogue)
                if fingerprint not in seen_dialogues and any('?' in line['text'] for line in dialogue) and sum(len(line['text'].split()) for line in dialogue)>=96:
                    seen_dialogues.add(fingerprint)
                    break
                if fingerprint in seen_dialogues or not any('?' in line['text'] for line in dialogue):
                    lines={};expand_keys=[]
                else:expand_keys=sorted(keys,key=lambda key:len(lines[key].split()))[:6]
            print(json.dumps({'check':'dialogue_line_repair','situation':index+1,'attempt':attempt+1,
                'invalid_keys':[key for key in keys if not valid_dialogue_line(lines.get(key))],
                'total_words':sum(len(value.split()) for value in lines.values() if isinstance(value,str))}),flush=True)
            feedback=f' Repair attempt {attempt+1}: keep natural 1-18 word turns, at least 96 total words, and include questions.'
        else:
            raise ValueError('Generated dialogue failed validation after six bounded attempts')
        summaries.append(dialogue[0]['text'])
        turns += [dict(**line, section='LISTEN', pause=.4) for line in dialogue]
        turns.append(dict(speaker='Emma', text="Now listen and repeat each sentence. Use the pause to speak out loud.",
                          section='REPEAT', pause=.6))
        turns += [dict(**line, section='REPEAT', pause=min(8., max(3., len(line['text'].split()) * .45)))
                  for line in dialogue]
        turns.append(dict(speaker='Emma', text="Your turn. Answer these questions in your own words.",
                          section='YOUR TURN', pause=2.))
        questions = [line for line in dialogue if '?' in line['text']][:3]
        if not questions:
            raise ValueError('Conversation must include questions for role play')
        turns += [dict(**line, section='YOUR TURN', pause=5.) for line in questions]
    turns.append(dict(speaker='Emma', text='Well done! Try these phrases in your own conversation today.',
                      section='FINISH', pause=1.))
    return validate_lesson(dict(format='english-fluency', level='A2', topic_id=topic_id, topic=topic,
        title=title, headline=headline, packaging_version=2, thumbnail_variant=last_variant + 1,
        description=package['description'].strip(),
        tags=package['tags'], turns=turns))
