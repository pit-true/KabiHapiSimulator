"""Local state machine. Run by XD_Eevee_NX; physical actions go through NX."""
from eevee_io import (ROOT,arrow,capture,hits,log,name_colour,nx,press,reader,record,state,
                      write_state)
from grass_id import trainer_id
from grass_rng import FPS,SeedDB,battle,distance,locate_result,name_plan,name_tick,starter,targets
import cv2
import json
import os
import time
import traceback

CAL=ROOT/'wii-timing.json'
RESULT=ROOT/'grass-success.json'
ATTEMPT=ROOT/'grass-pending-result.json'
LIMIT=20_000_000  # maximum raw LCG distance accepted on each soft reset
# Moltres burn (いますぐバトル→2人でバトル→さいきょう, 2P team ファイヤー/ジュカイン): idle at the
# battle command menu advances 69-82 per frame (Dolphin survey, 2026-12-04). Plan with the maximum
# so a burn never overshoots; the leftover is closed by further burns or party rerolls.
FIRE_MIN=200_000  # rerolls run ~4.2 s per 740; a burn cycle costs ~4.5 min
FIRE_RATE_MAX=83
FIRE_INTRO_FRAMES=1500
FIRE_INTRO_MAX=150_000
NAME_MIN=1500
NAME_MAX=4500  # keep the name wait near the calibrated length (~1000-3200 frames)

def dur(sec):
    """2923 -> '2923 秒（48分43秒）'; one hour or more adds 時間."""
    t=int(round(sec));h,m,x=t//3600,t%3600//60,t%60
    hms=f'{h}時間{m}分{x}秒' if h else f'{m}分{x}秒' if m else f'{x}秒'
    end=time.strftime('%H:%M',time.localtime(time.time()+sec))
    return f'{t} 秒（{hms}、{end}ごろ終了）' if m or h else f'{t} 秒'

class Recoverable(RuntimeError):
    """Party read / seed identification hiccup: a soft reset recovers it."""

REHEARSAL=ROOT/'rehearsal'  # file holding how many dry runs remain

def rehearsals_left():
    try:return int(REHEARSAL.read_text().strip() or 0)
    except (OSError,ValueError):return 0

def save_json(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)

def require(*words):
    for _ in range(3):
        im,lines=state()
        if hits(lines,*words):return im,lines
        time.sleep(.4)
    raise RuntimeError('想定した画面が出ていません（探した文字: '+'・'.join(words)+'）。読み取った文字: '+write_state(lines))

def menu(keys):
    for key,wait in keys:press(key,wait)

def yes_selected(im,lines):
    yes=hits(lines,'はい')
    no=hits(lines,'いえ')
    if len(yes)!=1 or len(no)!=1:return False
    selected=arrow(im,yes[0])
    return selected>=18 and selected>2*arrow(im,no[0])

def yes_now(words=('いえ',),tries=5,until=None):
    """Screen check with retries: the cursor arrow animates, so one frame can miss it."""
    for _ in range(tries):
        if until and time.perf_counter()>until:break
        im,lines=state()
        if hits(lines,*words) and yes_selected(im,lines):return im,lines
        time.sleep(.3)
    return None

def file_prompt():
    im,lines=state()
    if hits(lines,'ファイルを','ファイルの','ファイルが') and hits(lines,'作成','成しますか','つくり'):
        # Only the explicit file creation prompt, never a format prompt.
        if hits(lines,'フォーマット','初期化'):raise RuntimeError('メモリーカードの初期化画面が出たため停止しました')
        press('UP',.4)
        im,lines=state()
        if not yes_now(('作成','成しますか','つくり')):raise RuntimeError('セーブファイル作成の確認で「はい」が選ばれていません')
        press('A',6)
        im,lines=state()
        if hits(lines,'作成しました','つくりました'):press('A',2)

TITLE_BOXES={'new':(136,430,372,488),'cont':(490,744,372,488),'battle':(820,1140,372,488),
             'set':(610,864,518,566),'back':(914,1170,518,566)}  # 1280x720 capture

def title_cursor(im):
    # The selected title button has a bright frame (~110-180) against ~70 for the others.
    import numpy as np
    g=cv2.cvtColor(cv2.resize(im,(1280,720)),cv2.COLOR_BGR2GRAY)
    score={}
    for k,(x0,x1,y0,y1) in TITLE_BOXES.items():
        edge=np.concatenate([g[y0:y0+6,x0+20:x1-20].ravel(),g[y1-6:y1,x0+20:x1-20].ravel()])
        score[k]=np.percentile(edge,90)
    best=max(score,key=score.get)
    rest=sorted(score.values())[-2]
    if min(score.values())<55:return None  # menu not shown
    return best if score[best]-rest>8 else None

def to_party():
    # Known Japanese title route. Never allow a failed route to become a reset loop.
    press('B+X+START',2.0,3.0)
    for _ in range(45):press('B',.5)
    file_prompt()
    press('A',2.0);press('A',1.4)
    im,lines=state()
    if hits(lines,'ファイル'):
        file_prompt()
    # Title menu: 新しく / つづき / 対戦モード on the top row, せってい / もどる below.
    # The starting cursor differs (no save -> 新しく); steer by the highlighted frame.
    for _ in range(6):
        sel=title_cursor(capture())
        if sel=='battle':break
        if sel in ('set','back'):press('UP',.8)
        else:press('RIGHT',.8)
    else:raise RuntimeError(f'タイトルメニューで「対戦モード」を選べませんでした（選択中: {sel}）')
    menu([('A',1.6),('A',2),('A',1.7),('A',1.7)])
    party()  # screen and input check before any further action

def party():
    observed=[]
    for _ in range(8):
        capture()
        try:
            row=tuple(reader('party'))
        except (ValueError,TimeoutError):
            time.sleep(.35);continue
        if len(row)==6 and 0<=row[0]<5 and 0<=row[1]<5:
            if observed and observed[-1]==row:return row
            observed.append(row)
        time.sleep(.18)
    record(capture(),'party-fail')
    raise Recoverable('「さいきょう」のパーティを読み取れません（2回続けて同じ結果になりません）')

def reroll():
    press('B',1.5);press('A',1.5)
    return party()

def identify(db,first=None):
    first=first or reroll()
    for _ in range(12):
        second=reroll()
        if second==first:raise Recoverable('B→Aを押してもパーティが変わりません')
        seeds=db.solve(first,second)
        if len(seeds)==1:
            seed=next(iter(seeds))
            third=reroll()
            predicted,n=battle(seed)
            if predicted==third:return n
            first=third
        else:first=second
    raise Recoverable('続けて読んだパーティから、現在のseedを1つに絞れません')

def sample(im,name):
    p=ROOT/'refs'/'samples'/f'{name}.png'
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        cv2.imencode('.png',im)[1].tofile(str(p))

def to_fire_party():
    # From the COM party screen: back twice, 2人でバトル, さいきょう; reroll until 2P has Moltres.
    menu([('B',1.0),('B',1.0),('DOWN',.5),('A',2.0),('A',2.5)])
    for _ in range(40):
        im,lines=state()
        if hits(lines,'ファイヤー','ファイヤ'):
            sample(im,'2p-fire-party');return
        if not hits(lines,'はじめても','よいですか','はい'):
            raise Recoverable('「2人でバトル」のパーティ画面が出ていません。読み取った文字: '+write_state(lines))
        press('B',.7);press('A',1.5)
    raise Recoverable('40回作り直しても、ファイヤー入りのパーティが出ません')

def fire_burn(remaining):
    frames=FIRE_INTRO_FRAMES+max(0,remaining-FIRE_INTRO_MAX)/FIRE_RATE_MAX
    log(f'ファイヤーで {dur(frames/FPS)} 放置します（目標まで残り {remaining:,} 消費）')
    press('A',.1)                       # はい: start the battle
    time.sleep(frames/FPS)
    # Forfeit only from the command menu; a long send-out can still be playing.
    for _ in range(60):
        im,lines=state()
        if hits(lines,'こうさん','わざしょうさい','いちらん','とくせい'):
            sample(im,'command-menu');break
        time.sleep(1)
    else:
        record(im,'fire-nocommand');raise Recoverable('バトルのコマンド選択画面が出ません')
    press('START',1.0)
    for _ in range(10):
        im,lines=state()
        if hits(lines,'しますか'):
            sample(im,'forfeit-prompt');break
        time.sleep(.5)
    else:
        record(im,'fire-noforfeit');raise Recoverable('「こうさんしますか」の確認が出ません')
    press('DOWN',.4);press('A',1.0)     # はい
    quit_menu=cv2.imread(str(ROOT/'refs'/'quit_menu.png'))
    for _ in range(60):
        im=capture()
        # The small menu text often defeats OCR; match the menu box image instead.
        if cv2.minMaxLoc(cv2.matchTemplate(im,quit_menu,cv2.TM_CCOEFF_NORMED))[1]>.8:break
        time.sleep(1)
    else:
        record(im,'fire-noquit');raise Recoverable('降参後の「対戦をやめる」メニューが出ません')
    press('DOWN',.5);press('A',6.5)     # 対戦をやめる → 2P difficulty list
    menu([('B',1.0),('UP',.5),('A',2.0),('A',2.5)])  # コンピュータとバトル → さいきょう

def relocate(db,first=None,tries=3):
    # Re-read on the spot instead of soft-resetting: a reset throws away Moltres progress.
    for k in range(tries):
        try:return identify(db,first)
        except Recoverable as e:
            log(f'現在のseedを読み直します（{k+1}/{tries} 回目）: {e}')
            first=None
            time.sleep(1)
    raise Recoverable('読み直しても、現在のseedを特定できません')

def from_party_to_new():
    # Back out of the confirmation, difficulty, COM/2P and battle selection.
    for delay in [1.4,.9,1.6,2.0]:press('B',delay)
    for _ in range(6):
        sel=title_cursor(capture())
        if sel=='new':break
        if sel in ('set','back'):press('UP',.8)
        else:press('LEFT',.7)
    else:raise RuntimeError(f'タイトルメニューで「あたらしくはじめる」を選べませんでした（選択中: {sel}）')
    press('A',1.6)
    im,lines=require('はじめ','始め','あたら','新しく','消え','消して','レポート')
    if not hits(lines,'いえ'):raise RuntimeError('新規開始の確認画面が出ていません')
    press('UP',.45)
    if not yes_now():raise RuntimeError('新規開始の確認で「はい」が選ばれていません')
    time.sleep(1.3)
    if not yes_now():
        raise RuntimeError('待機中に「はい」からカーソルが外れました。画面をそのままにして停止します')

def name_and_wait(frame,bias):
    from_party_to_new()
    t=time.perf_counter()
    press('A',2.2)
    # First item is custom name. Keyboard: rows ア/カ/サ/タ (left) and ハ/マ/ヤ/ラ (right),
    # columns = vowels; X switches katakana -> hiragana. Type 「くさ」.
    press('A',1.8);press('X',.6)
    def keys(seq):
        for k in seq:press(k,.5,.15)   # 0.3 s spacing dropped a RIGHT on the Wii
    keys(['DOWN']+['RIGHT']*2+['A'])                           # く
    keys(['DOWN']+['LEFT']*2+['A'])                            # さ
    press('START',.8)
    im,lines=require('よろしい','いいです','よいです')
    if not hits(lines,'くさ'):
        record(im,'name-wrong')
        raise RuntimeError('名前が「くさ」と確認できないため、確定せずに停止します。読み取った文字: '+write_state(lines))
    # Stay on the same prompt until the scheduled input.
    prompt=record(im,'name')
    deadline=t+(frame-bias)/FPS
    if deadline<=time.perf_counter()+1:raise RuntimeError('名前確定の予定時刻までに、名前の入力が終わりません')
    log(f'名前を確定するまで、あと {dur(deadline-time.perf_counter())}（確認画面: {prompt.name}）')
    remaining=deadline-time.perf_counter()
    if remaining>9:time.sleep(remaining-9)
    ok=yes_now(('よろしい','いいです','よいです'),tries=4,until=deadline-2.5)
    if not ok:
        raise RuntimeError('名前確定の直前に「はい」が選ばれていません。画面をそのままにして停止します')
    verified,prompt_lines=ok
    yes_line=hits(prompt_lines,'はい')[0]
    no_line=hits(prompt_lines,'いえ')[0]
    # The cached text positions allow a second check without invoking OCR at the deadline.
    time.sleep(max(0,deadline-time.perf_counter()-.9))
    seen=False
    for _ in range(3):  # the arrow animates; any of a few frames showing it on はい is enough
        if time.perf_counter()>deadline-.15:break
        if yes_selected(capture(),[yes_line,no_line]):
            seen=True;break
    if not seen or time.perf_counter()>deadline:
        raise RuntimeError('名前確定の直前にカーソルが動いたか、予定時刻を過ぎました')
    time.sleep(max(0,deadline-time.perf_counter()))
    press('A',.1)
    time.sleep(77)
    menu([('DOWN',.5),('RIGHT',.5),('A',1.5),('RIGHT',.5),('A',7.5),
          ('A',4.5),('A',1.5),('A',1.5),('A',2.0)])
    press('START',1.3)
    require('ポケモン','ポケ','ケモン')
    menu([('A',1.6),('A',.75),('A',1.6)])

def get_result():
    im,lines=require('トレーナーメモ','もちもの','ノーマル','せいかく','おとうさん')
    ids=[];colours=[]
    for _ in range(3):
        im=capture()
        try:ids.append(trainer_id(im))
        except ValueError:ids.append(None)  # OCR sometimes misses the digits; stats locate the frame
        colours.append(name_colour(im))
    known=set(i for i in ids if i is not None)
    if len(known)>1 or len(set(colours))!=1:raise RuntimeError('3回読んだ表ID、または名前の文字色が一致しません')
    ids=[known.pop() if known else None]
    id_path=record(im,f'id-{ids[0]:05d}' if ids[0] is not None else 'id-unread')
    press('RIGHT',.7)
    results=[]
    for _ in range(2):
        im=capture()
        results.append(tuple(reader('stats')))
    if len(results[0])!=6 or results[0]!=results[1] or any(x<5 or x>45 for x in results[0]):
        raise RuntimeError('Lv.10の能力を、2回続けて同じ値で読めません')
    stats_path=record(im,'stats')
    return ids[0],colours[0],results[0],[str(id_path),str(stats_path)]

def save_and_story(result):
    for _ in range(8):press('B',.25)
    press('START',1.2)
    im,lines=require('レポート')
    # The starter save has no snag list yet, so it is the third menu item (index 2).
    # Verify the cursor against this launch's Pokemon-menu selection, then the report label.
    found=False
    for _ in range(7):
        items=hits(lines,'レポート')
        if items and arrow(im,items[0])>=18:
            found=True;break
        press('DOWN',.5);im,lines=state()
    if not found:raise RuntimeError('レポートのメニューでカーソルの位置を確かめられません。色違いの個体はセーブせずに残しています')
    press('A',1)
    require('レポート','記録')
    menu([('A',1),('UP',.45),('A',5.3)])
    im,lines=require('書きました','かきました','セーブしました','記録しました','かいた','書いた')
    result.update(stage='saved',saved_image=str(record(im,'saved')))
    save_json(RESULT,result)
    for _ in range(8):press('B',.2)
    handoff(result)

def handoff(result):
    log('ID 00000 のイーブイをセーブしました。ストーリー自動化（開始1・停止21）に移ります')
    result['stage']='story_requested'
    save_json(RESULT,result)
    nx('story')
    result['stage']='story_returned'
    save_json(RESULT,result)

def resume_pending():
    """Recheck a stopped attempt on both status pages; never reset on failure."""
    attempt = json.loads(ATTEMPT.read_text(encoding='utf8'))
    capture()
    before = list(reader('stats'))
    capture()
    if len(before) != 6 or before != list(reader('stats')):
        raise RuntimeError('中断した個体の能力画面を確認できません。画面を残して停止します')
    press('LEFT', .7)
    tid, colour, stats, images = get_result()
    if list(stats) != before or tid != 0:
        raise RuntimeError('再確認した個体のIDまたは能力が一致しません。画面を残して停止します')
    matches = locate_result(attempt['entry'], attempt['frame'], tid, stats, radius=350)
    if len(matches) != 1:
        raise RuntimeError('中断した個体のseedを一意に確認できません。画面を残して停止します')
    actual_frame, actual = matches[0]
    if actual not in targets() or actual['shiny'] != (colour == 'gold'):
        raise RuntimeError('中断した個体は目標条件と一致しません。画面を残して停止します')
    result = dict(actual=actual, actual_frame=actual_frame, entry=attempt['entry'],
                  images=images, colour=colour, stage='verified')
    save_json(RESULT, result)
    ATTEMPT.unlink()
    log(f'中断した個体を再確認: ID {tid:05d}、裏ID {actual["sid"]:05d}、能力 {stats}')
    save_and_story(result)

def run():
    if RESULT.exists():
        result=json.loads(RESULT.read_text(encoding='utf8'))
        if result.get('stage')=='saved':handoff(result)
        else:log(f"成功した個体があるため、新しい試行はしません（状態: {result.get('stage')}）")
        return
    if ATTEMPT.exists():
        resume_pending()
        return
    db=SeedDB(ROOT/'XDDB.bin')
    cfg=json.loads(CAL.read_text(encoding='utf8')) if CAL.exists() else {}
    bias=cfg.get('bias',607)
    calibrated='bias' in cfg
    # A new run can start from an overworld screen. Go to the title/battle
    # route immediately instead of attempting party OCR on that screen.
    failures=0;need_reset=True
    while True:
        try:
            if need_reset:
                need_reset=False
                to_party()  # may raise Recoverable again; counted below
            file_prompt()
            try:first=party()
            except RuntimeError:
                to_party()
                first=None
            seed=relocate(db,first)
            log(f'現在のseed: {seed:08X}')
            failures=0
            if calibrated and (ROOT/'fire-test').exists():
                # One short burn to verify the Moltres route on hardware, then continue normally.
                (ROOT/'fire-test').unlink()
                to_fire_party();fire_burn(400_000)
                before=seed;seed=relocate(db)
                log(f'ファイヤーの試験で {distance(before,seed):,} 消費しました')
            rehearsal=rehearsals_left()>0
            if rehearsal:
                log(f'リハーサル: このseedのまま名前入力から結果の判定までを通します（残り {rehearsals_left()} 回）')
            if calibrated and not rehearsal:
                d,e=min((distance(seed,t['seed']),t) for t in targets())
                if d>LIMIT:
                    log(f'一番近い目標まで {d:,} 消費。遠いのでソフトリセットします')
                    to_party()
                    continue
                while d>FIRE_MIN:
                    to_fire_party()
                    fire_burn(d)
                    seed=relocate(db)
                    log(f'現在のseed: {seed:08X}')
                    d,e=min((distance(seed,t['seed']),t) for t in targets())
                    if d>LIMIT:break
                if d>LIMIT:
                    log(f'目標を通り過ぎました（次の目標まで {d:,} 消費）。ソフトリセットします')
                    to_party();continue
                rolls=0
                while True:
                    d=distance(seed,e['seed'])
                    if d>LIMIT or d<NAME_MIN:break
                    if d<=NAME_MAX:
                        planned=name_plan(seed,NAME_MAX,NAME_MIN)
                        if planned:break
                    expected,next_seed=battle(seed)
                    try:actual=reroll()
                    except Recoverable:
                        seed=relocate(db);continue
                    if actual!=expected:seed=relocate(db,actual)
                    else:seed=next_seed
                    rolls+=1
                    if rolls%50==0:log(f'パーティを {rolls} 回作り直しました。目標まで残り {distance(seed,e["seed"]):,} 消費')
                if d>LIMIT or d<NAME_MIN:
                    to_party();continue
                frame,target=planned
            else:
                frame=2606
                at=seed
                for _ in range(frame):at=name_tick(at)
                target=starter(at)
        except Recoverable as e:
            failures+=1
            log(f'読み取りに失敗しました（{failures} 回目）: {e}。ソフトリセットします')
            if failures>=5:raise
            need_reset=True;continue
        log(f'名前入力に進みます。seed {seed:08X} から名前画面で {frame} フレーム待てば、表ID {target["tid"]:05d} の予定')
        name_and_wait(frame,bias)
        save_json(ATTEMPT,dict(entry=seed,frame=frame))
        tid,colour,stats,images=get_result()
        matches=locate_result(seed,frame,tid,stats,radius=350 if calibrated else 1000)
        if tid is None and len(matches)>1:
            # Stats alone can repeat within ±350 frames; past errors are within ±7, so keep the near one.
            matches=[m for m in matches if abs(m[0]-frame)<=30]
        if len(matches)!=1:
            raise RuntimeError(f'表ID {tid}・能力 {stats} に当てはまるフレームが、予定の前後に見つかりません。画面をそのままにして停止します')
        actual_frame,actual=matches[0]
        if tid is None:
            raise RuntimeError('表IDを画面から確認できません。画面を残して停止します')
        log(f'結果: 表ID {tid:05d}、能力 {stats}、予定とのずれ {actual_frame-frame:+d} フレーム')
        if actual['shiny']!=(colour=='gold'):
            raise RuntimeError('色違いかどうかが、計算と画面で食い違います。個体をそのままにして停止します')
        if actual in targets() and tid==0:
            result=dict(actual=actual,actual_frame=actual_frame,entry=seed,images=images,colour=colour,stage='verified')
            save_json(RESULT,result)
            ATTEMPT.unlink()
            save_and_story(result)
            return
        if colour=='gold' or tid==0:
            raise RuntimeError('目標以外の色違い、または条件外の表ID 00000が出ました。個体をそのままにして停止します')
        # Each sample implies an offset (bias used + error); follow the median of recent ones so
        # a single ±1 frame wobble does not swing the next attempt.
        hist=cfg.get('history',[])+[dict(bias=bias,error=actual_frame-frame,frame=frame)]
        cfg['history']=hist[-7:]
        implied=sorted(h['bias']+h['error'] for h in cfg['history'])
        bias=implied[len(implied)//2]
        calibrated=True
        cfg.update(bias=bias,observed=tid,frame_error=actual_frame-frame)
        save_json(CAL,cfg)
        log(f'名前確定の補正値を {bias} にしました（これまでのずれ: '+', '.join(f"{h['error']:+d}" for h in cfg['history'])+'）')
        if rehearsals_left()>0:REHEARSAL.write_text(str(rehearsals_left()-1))
        ATTEMPT.unlink()
        to_party()

