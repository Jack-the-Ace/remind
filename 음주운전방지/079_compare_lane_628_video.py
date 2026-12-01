# 079  같은 타깃 추적 기록과 원본 프레임으로 두 차선 모델을 비교합니다.
# 기존 카메라별 도로 영역과 공통 접촉 집계기를 사용하고, 결과를 별도 표에 씁니다.
# 실행 속도는 추적·HUD를 제외한 차선 판독 단계만 측정합니다.
import argparse
from collections import Counter
from importlib import import_module
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import torch

from preview_lane_track_197 import predict_lane
from redbox_lane_geometry import PaintCurve
from train_lane_smoke_197 import new_model

transfer = import_module("078_transfer_lane_628")
pair = import_module("072_review_target_videos")
highway = import_module("074_review_highway_target")
lane = pair.lane
root = Path(__file__).resolve().parent
output = root / "output"


def load(path):
    return json.loads((output/path).read_text(encoding="utf-8-sig"))


def inputs(name):
    if name in pair.NAMES:
        k = pair.NAMES.index(name)
        rows=load(f"mvp_review_pair/{name}_추적.json")
        pair.identity(k,rows)
        return (rows,load(f"mvp_review_pair/{name}_시계.json"),
                dict(zip(("left","right"),pair.SEEDS[k].values())))
    if name == "음주운전2":
        return load("mvp_review_drive2/선택추적.json"),load("mvp_review_drive2/주행시계.json"),highway.SEEDS
    if name == "졸음운전3":
        a = load("mvp_far_recheck/verified/observations.json")
        verified=load("mvp_far_recheck/verified/08_원거리_검증.json")
        return verified["frames"], None, a["seed"]
    if name == "졸음운전2":
        rows = load("mvp_review_drowsy/tracking/track.json")["rows"]
        return rows,None,[657,604,733,677]
    k = name[4]
    rows = load(f"mvp_review_contact/cases/normal{k}/lane_review.json")["frames"]
    seed = next(r["boundary"] for r in rows if r["boundary"])
    return rows,None,np.ravel(seed)


def run(name, model):
    rows, clock, seed = inputs(name)
    cap = cv2.VideoCapture(str(root/"videos"/(name+".mp4")))
    fps = cap.get(cv2.CAP_PROP_FPS)
    is_curve = clock is not None
    far = name == "졸음운전3"
    scene = lane.SceneLaneAnalysis(fps,[0,0,1,1] if is_curve else seed)
    curves = {k:PaintCurve(v) for k,v in seed.items()} if is_curve else {}
    timing = tuple(torch.cuda.Event(enable_timing=True) for _ in range(2))
    gpu = []
    def predict(img,size=(640,400)):
        mask,ms = predict_lane(model,img,"cuda",size,timing)
        gpu.append(ms)
        return mask
    cap.set(cv2.CAP_PROP_POS_FRAMES, rows[0]["frame"]-1)
    events, ready, start = [],0,perf_counter()
    previous = rows[0]["frame"]-1
    for idx,r in enumerate(rows):
        f = r["frame"]
        if f != previous+1:
            cap.set(cv2.CAP_PROP_POS_FRAMES,f-1)
        previous = f
        ok, image = cap.read()
        if not ok:
            raise ValueError((name,f))
        h,w=image.shape[:2]
        t=r.get("seconds", (f-1)/fps)
        box=(r.get("car") or {}).get("box") if is_curve else r.get("box")
        if is_curve:
            full=np.zeros((h,w),np.uint8)
            if name=="음주운전2":
                tiles=[(0,205,w,h),(555,265,1020,430)]
                kernel=3
            else:
                tiles=[(0,round(h*(.5 if name==pair.NAMES[0] else .58)),w,h)]
                kernel=5
            for x,y,X,Y in tiles:
                tile=cv2.resize(predict(image[y:Y,x:X]),(X-x,Y-y),interpolation=cv2.INTER_NEAREST)
                full[y:Y,x:X] |= cv2.dilate(tile,np.ones((kernel,kernel),np.uint8))
            reset=name==pair.NAMES[1] and f==586
            if reset:
                curves["right"]=PaintCurve([(870,545),(889,575),(1013,690)])
            if name=="음주운전2":
                image=highway.balance_road(image,full)
                if box and box[3]>=h-5:
                    box=None
            found,state=scene.evaluate_curves(f,t,image,box,r["cars"],full,curves,clock[idx],"right" if reset else None)
        elif far:
            found,state=scene.evaluate(f,t,image,box,r["boundary"],r["lane_observation"],r["support_gap_px"],
                                       r["other_boxes"],lambda crop:predict(crop,(384,240)))
        else:
            # 일반 주행 비교에서는 같은 시작 경계를 두 모델의 전체 화면 마스크에서 각각 다시 찾습니다.
            scale=np.array([640/w,400/h])
            if idx==0:
                boundary=lane.Boundary((np.asarray(seed).reshape(2,2)*scale).ravel())
            boxes=[np.array(box)*np.tile(scale,2)] if box else []
            support=boundary.detect(predict(image),boxes)
            ends=boundary.endpoints(support,scale)
            status,gap="boundary_missing",None
            if box and ends:
                point=np.array([(box[0]+box[2])/2,box[3]])*scale
                _,_,status=boundary.classify(point,support,boxes)
                gap=float(min(abs(support-point[1])))
            found,state=scene.evaluate(f,t,image,box,ends,status,gap,[],lambda crop:predict(crop,(384,240)))
        ready+=int(state["counting"])
        events.extend(dict(frame=f,seconds=t,label=e["label"]) for e in found)
    cap.release()
    return dict(frames=len(rows),ready=ready,ratio=ready/len(rows),fps=len(rows)/(perf_counter()-start),
                inference_ms=float(np.mean(gpu)),counts=dict(Counter(e["label"] for e in events)),events=events)


def replay_paint(folder):
    # 졸음운전2 제출본의 흰 도색 판독 경로는 신경망 교체와 독립적으로 비교합니다.
    demo=import_module("068_render_drowsy_demo")
    rows,_,_=inputs("졸음운전2")
    cap=cv2.VideoCapture(str(root/"videos/졸음운전2.mp4"))
    try:
        demo.measure_boundary(cap,rows)
        events=lane.analyze_contact_rows(rows,cap.get(cv2.CAP_PROP_FPS))
    finally:
        cap.release()
    (folder/"drowsy2_paint.json").write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",type=Path,required=True)
    folder=parser.parse_args().run
    replay_paint(folder)
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    results={}
    for label,path in [("baseline",transfer.BASE),("candidate",folder/"best.pt")]:
        model=new_model("cuda").eval()
        model.load_state_dict(torch.load(path,map_location="cpu",weights_only=True)["model_state_dict"])
        results[label]={}
        for name in ["졸음운전2","졸음운전3",*pair.NAMES,"음주운전2","차선변경1_깜빡이_정당","차선변경2_깜빡이_정당"]:
            results[label][name]=run(name,model)
            (folder/"videos.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
            print(label,name,results[label][name]["counts"],flush=True)


if __name__=="__main__":
    main()

