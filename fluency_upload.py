"""Explicit English video details and recoverable English caption-track upload."""
import json
import time


def video_body(story, description, category):
    body = {'snippet': {'title':story['title'], 'description':description, 'tags':story['tags'],
        'categoryId':category, 'defaultLanguage':'en'},
        'status': {'privacyStatus':'private', 'selfDeclaredMadeForKids':False}}
    if story.get('format') in ('english-fluency','motivational-v1'):
        body['snippet']['defaultAudioLanguage'] = 'en'
        body['status'].update(license='youtube', embeddable=True, publicStatsViewable=True)
        if story.get('format')=='motivational-v1':
            body['status']['containsSyntheticMedia']=True
    return body


def ensure_captions(store, key, state, root):
    """List-before-insert; an ambiguous insert cannot create another track silently."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from workflow import required
    client = build('youtube','v3', credentials=Credentials.from_authorized_user_info(
        json.loads(required('YOUTUBE_TOKEN_JSON'))), cache_discovery=False)
    if not state.get('thumbnail_uploaded'):
        path = root/'thumbnail.jpg'
        if not path.exists():
            file_id=store.find(f"runs/{required('SAVED_RUN_ID')}/thumbnail.jpg")
            if not file_id:
                raise RuntimeError('Saved thumbnail missing; retain private media')
            store.download(file_id,path)
        client.thumbnails().set(videoId=state['video_id'],media_body=MediaFileUpload(str(path))).execute()
        state['thumbnail_uploaded']=True; store.save(key,state)
    name = 'English motivational narration' if state.get('format')=='motivational-v1' else 'English conversation'
    items = client.captions().list(part='snippet',videoId=state['video_id']).execute().get('items',[])
    matches = [item for item in items if item['snippet'].get('language')=='en' and item['snippet'].get('name')==name]
    if len(matches)>1:
        raise RuntimeError('Duplicate English caption tracks require reconciliation')
    if not matches:
        if state.get('captions_upload_started'):
            raise RuntimeError('Caption insert outcome ambiguous. Reconcile existing track before another insertion')
        path = root/'captions.srt'
        if not path.exists():
            file_id = store.find(f"runs/{required('SAVED_RUN_ID')}/captions.srt")
            if not file_id:
                raise RuntimeError('Saved English captions missing; keep video private and retain media')
            store.download(file_id,path)
        state['captions_upload_started']=True; store.save(key,state)
        result=client.captions().insert(part='snippet', body={'snippet':{
            'videoId':state['video_id'],'language':'en','name':name,'isDraft':False}},
            media_body=MediaFileUpload(str(path),mimetype='application/octet-stream')).execute()
        caption_id=result['id']
    else:
        caption_id=matches[0]['id']
    state['caption_id']=caption_id; store.save(key,state)
    deadline=time.monotonic()+600
    while True:
        items=client.captions().list(part='snippet',videoId=state['video_id'],id=caption_id).execute().get('items',[])
        if not items or items[0]['snippet'].get('status')=='failed':
            raise RuntimeError('English captions unavailable or failed processing')
        if items[0]['snippet'].get('status')=='serving':
            break
        if time.monotonic()>=deadline:
            raise RuntimeError('English captions still processing; retain private assets')
        time.sleep(10)
    state['captions_uploaded']=True; store.save(key,state)


def lesson_description(lesson, captions):
    """Build chapters from the final caption times, including speaking pauses."""
    import re
    blocks=re.split(r'\n\s*\n', captions.read_text().strip())
    cues=[]
    def seconds(value):
        h,m,s=value.replace(',', '.').split(':')
        return int(h)*3600+int(m)*60+float(s)
    for block in blocks:
        lines=block.splitlines()
        if len(lines)<3 or ' --> ' not in lines[1]:
            raise ValueError('Invalid final captions for lesson chapters')
        begin,end=lines[1].split(' --> ')
        cues.append((seconds(begin),seconds(end),' '.join(lines[2:])))
    chapters=[];cursor=0;previous=None;conversation=0
    labels={'LISTEN':'Listen to the conversation','REPEAT':'Listen and repeat',
            'YOUR TURN':'Your turn to speak','FINISH':'Practice recap'}
    for turn in lesson['turns']:
        if cursor>=len(cues) or cues[cursor][2]!=turn['text']:
            raise ValueError('Final captions differ from lesson turns')
        start=cues[cursor][0]
        section=turn['section']
        if section!=previous:
            if section=='LISTEN':conversation+=1
            label=f"Conversation {conversation} - {labels[section]}"
            if not chapters or start-chapters[-1][0]>=10:
                chapters.append((int(start),label))
            previous=section
        cursor+=1
        if turn.get('pause',.35)>0 and section in ('REPEAT','YOUR TURN'):
            if cursor>=len(cues) or cues[cursor][2]!=turn['text']:
                raise ValueError('Final practice captions differ from lesson turns')
            cursor+=1
    if cursor!=len(cues):
        raise ValueError('Unexpected final caption entries')
    while len(chapters)>1 and cues[-1][1]-chapters[-1][0]<10:
        chapters.pop()
    if len(chapters)<3 or chapters[0][0]!=0:
        raise ValueError('At least three accurately timed lesson chapters are required')
    def stamp(value):
        h,rest=divmod(value,3600);m,s=divmod(rest,60)
        return f'{h}:{m:02}:{s:02}' if h else f'{m:02}:{s:02}'
    text=lesson['description']+'\n\nChapters\n'
    text+='\n'.join(f'{stamp(t)} {label}' for t,label in chapters)
    text+='\n\n#EnglishConversation #EnglishSpeakingPractice #A2English #EnglishListening #LearnEnglish'
    return text
