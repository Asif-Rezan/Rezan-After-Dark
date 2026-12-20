"""Nine-minute original motivation; saved AI assets, 5-second shots, parallel CPU render."""
import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import subprocess

from fluency_pipeline import context, download
from fluency_video import digest, file_hash
from workflow import duration

PARTS = 18
SHOTS = 108
SECONDS = 540
FORMAT = 'motivational-v1'


def ask(prompt, properties):
    from story_cpu import request_story, MODEL_ID
    schema = dict(type='object', properties=properties, required=list(properties), additionalProperties=False)
    result = request_story('chat/completions', dict(model=MODEL_ID, max_completion_tokens=4200,
        seed=int(digest(prompt)[:8],16) % (2**31-3),
        messages=[dict(role='user', content=prompt)], response_format=dict(type='json_schema',
        json_schema=dict(name='motivation', schema=schema))))
    return json.loads(result['choices'][0]['message']['content'])


def validate_plan(plan):
    if plan.get('format') != FORMAT or not 15 <= len(plan['title']) <= 100:
        raise ValueError('Invalid motivational episode identity/title')
    if not 3 <= len(plan['tags']) <= 25 or sum(len(t)+1 for t in plan['tags']) > 450:
        raise ValueError('Invalid YouTube tags')
    if not 2 <= len(plan['thumbnail_text'].split()) <= 5:
        raise ValueError('Thumbnail needs 2–5 readable words')
    chapters = plan['chapters']
    if len(chapters) != 12:
        raise ValueError('Expected twelve 45-second chapters')
    for chapter in chapters:
        if not 95 <= len(chapter['narration'].split()) <= 150:
            raise ValueError('Each chapter needs 95–150 spoken words')
        if len(chapter['images']) != 9 or any(len(p.split()) < 8 for p in chapter['images']):
            raise ValueError('Each chapter needs nine specific photographic shot prompts')
    if len({p for c in chapters for p in c['images']}) != SHOTS:
        raise ValueError('Image prompts must be distinct')
    if len(plan['description']) > 3500 or not plan['description'].strip():
        raise ValueError('Invalid description')
    return plan


def spoken_sentences(text):
    """Complete natural sentences only; never cut an utterance to meet a word count."""
    return [part.strip() for part in re.split(r'(?<=[.!?])\s+',text.strip())
            if len(part.split())>=4 and part.rstrip().endswith(('.', '!', '?'))]


def narration_chapter(topic, title, index, prior):
    """Keep natural prose and extend short drafts with new, concrete substance."""
    accepted=[];seen=set();feedback=''
    for attempt in range(6):
        count=sum(len(p.split()) for p in accepted)
        if attempt==0:
            instruction=('Write a complete, natural 110-word spoken motivational passage. '
                'Use about eight sentences with a relatable situation, practical advice and a concrete action. ')
        else:
            instruction=('Write ONLY NEW material continuing the accepted passage. '
                'Add a concrete everyday example and explain the next practical action in 40–65 words. '
                'Do not rewrite or summarize accepted sentences. ')
        response=ask(instruction+'Topic: '+topic+'. Chapter '+str(index+1)+' of 12: '+title+
            '. No headings, quotations, celebrity claims, studies, guarantees or stage directions. '
            'Use complete sentences; there is NO exact sentence word count. '
            'The first chapter hooks immediately; the last ends with one small action. '
            'Previous chapters: '+json.dumps(prior)+'. Accepted passage: '+' '.join(accepted)+
            f'. Current measured length {count} words. Draft {attempt+1}. '+feedback,
            dict(narration=dict(type='string')))['narration']
        added=0
        for sentence in spoken_sentences(response):
            normalized=' '.join(re.findall(r"[a-z0-9]+",sentence.casefold()))
            size=len(sentence.split())
            if normalized in seen or count+size>150:
                continue
            seen.add(normalized);accepted.append(sentence);count+=size;added+=size
        print(json.dumps(dict(stage='narration_progress',chapter=index+1,attempt=attempt+1,
            accepted_words=count,new_words=added,passed=95<=count<=150)),flush=True)
        if 95<=count<=150:
            return ' '.join(accepted)
        feedback=('Last response added no usable new material. Use a different specific example, '
                  'setting and action, avoiding these repeated sentences: '+response if not added else
                  'Continue the example with its practical consequence; do not repeat the introduction.')
    raise ValueError(f'Chapter {index+1} could not produce enough distinct natural narration after six attempts; no video published')


def chapter_images(topic, title, narration):
    feedback = ''
    for attempt in range(3):
        images = ask('Plan nine DIFFERENT cinematic photographic shots in order, one per five seconds, '
            'for the actual narration below. Each prompt needs at least eight descriptive words. '
            'Ultra realistic photographs, believable anatomy, real locations, natural light, varied '
            'wide/medium/detail framing; no text, logos, fantasy or horror. Topic: '+topic+
            '. Chapter: '+title+'. Narration: '+narration+feedback,
            dict(images=dict(type='array',items=dict(type='string'),minItems=9,maxItems=9)))['images']
        if len(images)==9 and len(set(images))==9 and all(len(p.split())>=8 for p in images):
            return images
        feedback = '. Previous prompts failed count, uniqueness or detail checks: '+json.dumps(images)+'. Rewrite all nine with at least eight words each.'
    raise ValueError('Visual plan failed bounded repair; saved narration is preserved')


def create_plan(history, draft=None, save=None):
    text = dict(type='string')
    recent = [h.get('title','') for h in history[-50:]]
    persist = save or (lambda value: None)
    plan = draft
    if plan is None:
        for attempt in range(3):
            candidate = ask('Create an original English MOTIVATIONAL video, not a language lesson or horror. '
                'A grounded inspiring topic about discipline, resilience, confidence or starting again. '
                'No medical/financial guarantees, invented research, celebrity quotes or shaming. '
                'Specific curiosity-led SEO title (15–100 characters), useful description, relevant tags, '
                '2–5-word uppercase thumbnail_text and a cinematic photographic thumbnail_prompt with ONE '
                'large expressive fully clothed adult and a meaningful topic-specific prop; clear empty '
                'space on left for headline, no generated text. Give twelve progressive chapter_titles, '
                'first hook, middle actionable steps, last concrete takeaway. Avoid these recent titles: '+
                json.dumps(recent)+f'. Candidate attempt {attempt+1}.',
                dict(title=text, description=text, tags=dict(type='array',items=text,minItems=5,maxItems=15),
                     thumbnail_text=text, thumbnail_prompt=text,
                     chapter_titles=dict(type='array',items=text,minItems=12,maxItems=12)))
            if candidate['title'].casefold() in {t.casefold() for t in recent}:
                continue
            if (not 15<=len(candidate['title'])<=100 or not 2<=len(candidate['thumbnail_text'].split())<=5
                    or sum(len(t)+1 for t in candidate['tags'])>450 or len(candidate['description'])>3500):
                continue
            plan=dict(candidate,format=FORMAT,chapters=[])
            persist(plan)
            break
        else:
            raise ValueError('Repeated or invalid video metadata; bounded regeneration exhausted')
    for index,title in enumerate(plan['chapter_titles']):
        if index < len(plan['chapters']):
            chapter=plan['chapters'][index]
        else:
            chapter=dict(title=title,narration=narration_chapter(plan['title'],title,index,
                [c['narration'] for c in plan['chapters']]))
            plan['chapters'].append(chapter);persist(plan)
        if 'images' not in chapter:
            chapter['images']=chapter_images(plan['title'],title,chapter['narration']);persist(plan)
    return validate_plan(plan)


def command(args):
    subprocess.run([str(x) for x in args],check=True,timeout=1800)


def fit_voice(source, target, seconds=45):
    tempo=duration(source)/seconds
    if not .75 <= tempo <= 1.3:
        raise ValueError(f'Narration pacing outside natural correction range: {tempo:.2f}')
    command(['ffmpeg','-y','-v','error','-i',source,'-af',
        f'atempo={tempo:.8f},apad,atrim=duration={seconds},afade=t=in:d=0.04,afade=t=out:st={seconds-.12}:d=0.12',
        '-ar','24000','-ac','1',target])


def shot_filter(index):
    # Oversampled zoom/pan avoids subpixel jitter. Alternate directions per shot.
    zoom="1.08-0.0004*on" if index%2 else "1.02+0.0004*on"
    x="(iw-iw/zoom)*on/149" if index%3 else "(iw-iw/zoom)*(1-on/149)"
    return ("scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        f"zoompan=z='{zoom}':x='{x}':y='(ih-ih/zoom)/2':d=150:s=1280x720:fps=30,"
        "eq=contrast=1.025:saturation=1.04,vignette=PI/5,"
        "fade=t=in:d=0.15,fade=t=out:st=4.85:d=0.15,format=yuv420p")


def concat(paths, output, audio=False):
    listing=output.with_suffix('.txt')
    listing.write_text(''.join("file '"+str(p.resolve())+"'\n" for p in paths))
    command(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',listing,
        '-c','copy',output])


def execute(stage, root, part=0):
    store, run_id=context(root);prefix=f'runs/{run_id}/'
    state=store.load(prefix+'state.json',{})
    if stage in ('upload','verify','cleanup') and (state.get('format')=='english-fluency' or (not state and store.find(prefix+'lesson.json'))):
        from fluency_pipeline import execute as legacy_execute
        return legacy_execute(stage,root)
    if stage in ('verify','cleanup'):
        if state.get('format')==FORMAT:
            from fluency_upload import ensure_captions
            ensure_captions(store,prefix+'state.json',state,root)
        from daily_publish import main
        verified=main(cleanup_media=stage=='cleanup',include_previous=stage=='cleanup')
        if stage=='verify' and os.getenv('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write(f'verified={str(verified).lower()}\n')
        return
    if stage=='upload':
        from workflow import upload_private
        from fluency_upload import ensure_captions
        if state.get('phase')=='upload_started':raise RuntimeError('Ambiguous upload; reconcile before retry')
        if state.get('phase') in ('uploaded','complete','verified_public','verified_private'):
            ensure_captions(store,prefix+'state.json',state,root);return
        plan=validate_plan(store.load(prefix+'motivation.json',{}))
        report=store.load(prefix+'motivation-validation.json',{})
        if report.get('plan_hash')!=digest(plan):raise RuntimeError('Missing matching completed render')
        for name in ('video.mp4','thumbnail.jpg','captions.srt'):
            download(store,run_id,root,name,report['hashes'][name])
        story=dict(plan)
        chapters='\n'.join(f'{i*45//60:02}:{i*45%60:02}'+' '+c['title'] for i,c in enumerate(plan['chapters']))
        story['description']+='\n\nChapters\n'+chapters+'\n\nOriginal motivational narration. AI-generated visuals and synthetic voice. General encouragement, not professional advice.'
        state=dict(phase='prepared',format=FORMAT,story=story,hash=digest(plan),publication_mode=os.getenv('YOUTUBE_PUBLICATION_MODE','private'))
        store.save(prefix+'state.json',state)
        upload_private(root/'video.mp4',root/'thumbnail.jpg',story,state,store,prefix+'state.json',category='27')
        ensure_captions(store,prefix+'state.json',state,root);return
    if state.get('phase') in ('upload_started','uploaded','complete','verified_public','verified_private'):
        raise RuntimeError('Never regenerate assets after upload')
    if stage=='prepare':
        if os.getenv('DAILY_ENABLED')!='true':raise RuntimeError('Daily generation disabled')
        plan=store.load(prefix+'motivation.json',None)
        if plan is None:
            history=store.load('motivation-history.json',[])
            draft=store.load(prefix+'motivation-draft.json',None)
            plan=create_plan(history,draft=draft,save=lambda value:store.save(prefix+'motivation-draft.json',value))
            store.save(prefix+'motivation.json',plan)
            history.append(dict(run=run_id,title=plan['title']))
            store.save('motivation-history.json',history[-100:])
        validate_plan(plan);return
    plan=validate_plan(store.load(prefix+'motivation.json',{}));identity=digest(plan)
    if stage=='voice':
        from voice_cpu import generate
        paths=[];captions=[];cue=1
        for i,chapter in enumerate(plan['chapters']):
            raw=root/f'voice-{i}.wav';fitted=root/f'fitted-{i}.wav'
            generate(chapter['narration'],raw,voice='am_michael',speed=.95,pitch=0)
            fit_voice(raw,fitted);paths.append(fitted)
            phrases=re.split(r'(?<=[.!?])\s+',chapter['narration']);cursor=i*45
            total=sum(len(p.split()) for p in phrases)
            for phrase in phrases:
                end=cursor+45*len(phrase.split())/total
                def srt(t):
                    ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
                captions.append(f'{cue}\n{srt(cursor)} --> {srt(end)}\n{phrase}\n');cue+=1;cursor=end
        concat(paths,root/'narration.wav',True)
        (root/'captions.srt').write_text('\n'.join(captions))
        for name in ('narration.wav','captions.srt'):store.upload(root/name,prefix+name)
        store.save(prefix+'motivation-voice.json',dict(plan_hash=identity,seconds=SECONDS,
            hashes={n:file_hash(root/n) for n in ('narration.wav','captions.srt')}))
    elif stage in ('images','thumbnail'):
        from image_cpu import generate
        if stage=='images':
            prompts=[p for c in plan['chapters'] for p in c['images']]
            hashes={}
            for i in range(part*6,(part+1)*6):
                name=f'shot-{i:03}.png'
                saved=store.load(prefix+name+'.json',{})
                if saved.get('plan_hash')==identity and store.find(prefix+name):
                    hashes[name]=saved['sha256'];continue
                generate(prompts[i],root/name,seed=int(identity[:8],16)+i,photographic=True)
                store.upload(root/name,prefix+name);hashes[name]=file_hash(root/name)
                store.save(prefix+name+'.json',dict(plan_hash=identity,sha256=hashes[name]))
            store.save(prefix+f'images-{part}.json',dict(plan_hash=identity,hashes=hashes))
        else:
            from PIL import Image,ImageDraw,ImageFont
            generate(plan['thumbnail_prompt'],root/'thumbnail-source.png',seed=int(identity[:8],16)+500,photographic=True)
            img=Image.open(root/'thumbnail-source.png').convert('RGB').resize((1280,720))
            draw=ImageDraw.Draw(img)
            words=plan['thumbnail_text'].upper().split()
            for size in range(112,39,-2):
                font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',size)
                if all(draw.textbbox((0,0),w,font=font)[2]<640 for w in words) and len(words)*(size+12)<650:break
            else:raise ValueError('AI thumbnail text cannot fit safely; regenerate copy')
            for i,w in enumerate(words):draw.text((40,55+i*(size+12)),w,font=font,fill='#fff235' if i%2==0 else 'white',stroke_width=5,stroke_fill='black')
            img.save(root/'thumbnail.jpg',quality=95)
            store.upload(root/'thumbnail.jpg',prefix+'thumbnail.jpg')
            store.save(prefix+'motivation-thumbnail.json',dict(plan_hash=identity,sha256=file_hash(root/'thumbnail.jpg')))
    elif stage=='render':
        manifest=store.load(prefix+f'images-{part}.json',{})
        if manifest.get('plan_hash')!=identity:raise RuntimeError('Images belong to another plan')
        clips=[]
        for i in range(part*6,(part+1)*6):
            name=f'shot-{i:03}.png';source=download(store,run_id,root,name,manifest['hashes'][name]);clip=root/f'shot-{i:03}.mp4'
            command(['ffmpeg','-y','-v','error','-i',source,'-vf',shot_filter(i),'-frames:v','150',
                '-an','-c:v','libx264','-preset','fast','-crf','20','-threads','2',clip]);clips.append(clip)
        name=f'render-{part:03}.mp4';concat(clips,root/name)
        store.upload(root/name,prefix+name)
        store.save(prefix+f'motivation-render-{part}.json',dict(plan_hash=identity,sha256=file_hash(root/name)))
    elif stage=='assemble':
        clips=[]
        for i in range(PARTS):
            m=store.load(prefix+f'motivation-render-{i}.json',{})
            if m.get('plan_hash')!=identity:raise RuntimeError('Missing matching render partition')
            p=download(store,run_id,root,f'render-{i:03}.mp4',m['sha256'])
            if abs(duration(p)-30)>.05:raise RuntimeError('Invalid rendered partition length')
            clips.append(p)
        concat(clips,root/'visual.mp4')
        m=store.load(prefix+'motivation-voice.json',{})
        if m.get('plan_hash')!=identity:raise RuntimeError('Voice belongs to another episode')
        for name,sha in m['hashes'].items():download(store,run_id,root,name,sha)
        thumb=store.load(prefix+'motivation-thumbnail.json',{})
        if thumb.get('plan_hash')!=identity:raise RuntimeError('Thumbnail belongs to another episode')
        download(store,run_id,root,'thumbnail.jpg',thumb['sha256'])
        command(['ffmpeg','-y','-v','error','-i',root/'visual.mp4','-i',root/'narration.wav','-map','0:v','-map','1:a',
            '-c:v','copy','-c:a','aac','-b:a','192k','-af','loudnorm=I=-16:TP=-1.5:LRA=7','-t','540','-movflags','+faststart',root/'video.mp4'])
        if not 480<=duration(root/'video.mp4')<=600:raise RuntimeError('Video outside 8–10 minutes')
        store.upload(root/'video.mp4',prefix+'video.mp4')
        store.save(prefix+'motivation-validation.json',dict(plan_hash=identity,seconds=duration(root/'video.mp4'),
            hashes={n:file_hash(root/n) for n in ('video.mp4','thumbnail.jpg','captions.srt')}))
    else:raise ValueError('Unknown stage')
    print(json.dumps(dict(stage=stage,part=part,passed=True)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['prepare','voice','images','thumbnail','render','assemble','upload','verify','cleanup'])
    p.add_argument('--part',type=int,choices=range(PARTS),default=0);p.add_argument('--output',type=Path,default=Path('output/motivation'))
    a=p.parse_args();execute(a.stage,a.output,a.part)
