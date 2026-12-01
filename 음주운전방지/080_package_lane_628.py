# 080  추가 학습 후보의 정답 비교 사진과 제출용 데이터 명세를 만듭니다.
# 검증 사진에서 두 모델의 성공·실패 예를 고르고 데이터 출처·분할과 생성 코드를 묶습니다.
# 로컬 마스크는 복원에 사용합니다. 제출 ZIP에는 이미지·라벨·마스크 원본을 넣지 않습니다.
import argparse
import csv
import importlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np
import torch

from train_lane_smoke_197 import load_samples, new_model

work = importlib.import_module("078_transfer_lane_628")
audit = work.audit


@torch.inference_mode()
def examples(folder):
    models = []
    for path in [work.BASE, folder/"best.pt"]:
        model = new_model("cuda").eval()
        model.load_state_dict(torch.load(path,map_location="cpu",weights_only=True)["model_state_dict"])
        models.append(model)
    # 두 가중치에서 같은 학습 자료·같은 손실식을 다시 계산해 비교합니다.
    used=work.read(folder/"used.csv")
    learned=[r for r in used if r["split"]=="train"]
    xx,yy=work.partial([r for r in learned if r["dataset"]=="628"])
    rx,ry=work.prepare([r for r in learned if r["dataset"]=="197"],work.SIZE).tensors
    objective={}
    for tag,model in zip(("baseline","candidate"),models):
        total=0.
        for x,y,a,b in zip(xx.split(4),yy.split(4),rx.split(4),ry.split(4)):
            full,part=model(torch.cat([a,x]).cuda())["out"].chunk(2)
            loss=work.loss_fn(full,b.cuda())+.1*torch.nn.functional.softplus(-part[y.cuda()]).mean()
            total+=loss.item()*len(a)
        objective[tag]=total/len(rx)
    (folder/"train_comparison.json").write_text(json.dumps(objective,indent=2),encoding="utf-8")
    # 대표 7장 외에 분할이 끝난 검증 묶음의 모든 단일 실선도 평가합니다.
    all_val=[r for r in work.read(audit.OUT/"manifest.csv") if r["split"]=="val" and int(r["positive"])]
    xx,yy=work.partial(all_val)
    per_group=[]
    for tag,model in zip(("baseline","candidate"),models):
        pred=torch.cat([(model(x.cuda())["out"]>=0).cpu() for x in xx.split(4)])
        for group in sorted({r["capture_group"] for r in all_val}):
            sel=[i for i,r in enumerate(all_val) if r["capture_group"]==group]
            positives=int(yy[sel].sum())
            hits=int((pred[sel]&yy[sel]).sum())
            per_group.append(dict(model=tag,group=group,frames=len(sel),positive=positives,hits=hits,
                                  recall=hits/positives))
    audit.table(folder/"628_val_groups.csv",per_group)
    stats, panels = [], []
    rows = work.read(work.SPLITS/"val.csv")
    for i in range(0,len(rows),4):
        batch = rows[i:i+4]
        tensors,_ = load_samples(batch,work.SIZE)
        x,y = tensors.tensors
        masks = [(model(x.cuda())["out"] >= 0).cpu().numpy()[:,0] for model in models]
        for j,r in enumerate(batch):
            truth = y[j,0].numpy().astype(bool)
            old,new = [m[j] for m in masks]
            a,b = [float((m & truth).sum()/(m | truth).sum()) for m in (old,new)]
            stats.append(dict(photo=Path(r["jpg"]).name,baseline_iou=a,candidate_iou=b,difference=b-a))
            im=cv2.cvtColor(((x[j].permute(1,2,0).numpy()+1)*127.5).round().astype(np.uint8),cv2.COLOR_RGB2BGR)
            thumbs=[]
            for title,mask in [("197 truth",truth),("baseline",old),("628 candidate",new)]:
                overlay=im.copy()
                overlay[mask]=(0,255,0)
                overlay=cv2.addWeighted(im,.4,overlay,.6,0)
                overlay=cv2.resize(overlay,(384,240))
                cv2.putText(overlay,title,(8,24),cv2.FONT_HERSHEY_SIMPLEX,.6,(255,255,255),1,cv2.LINE_AA)
                thumbs.append(overlay)
            panels.append(np.hstack(thumbs))
    audit.table(folder/"validation_images.csv",stats)
    order=sorted(range(len(stats)),key=lambda n:stats[n]["difference"])
    for label,idx in [("largest_drop",order[0]),("largest_gain",order[-1])]:
        cv2.imencode(".jpg",panels[idx])[1].tofile(folder/(label+"_"+stats[idx]["photo"]))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",type=Path,required=True)
    folder=parser.parse_args().run.resolve()
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    examples(folder)
    pack=folder/"제출명세"
    pack.mkdir(exist_ok=True)
    rows=work.read(audit.OUT/"manifest.csv")
    root,=audit.ROOT.glob("dataSetSn_628_light*")
    for r in rows:
        for k in ["jpg","json"]:
            r[k]=Path(r[k]).relative_to(root).as_posix()
        if r["mask"]:
            r["mask"]="masks/"+Path(r["mask"]).name
    for split in ["train","val","test"]:
        audit.table(pack/(split+"_628.csv"),[r for r in rows if r["split"]==split])
    used=work.read(folder/"used.csv")
    for r in used:
        for k in ["jpg","json","mask"]:
            path=Path(r[k])
            r[k]=path.relative_to(audit.ROOT).as_posix() if path.is_relative_to(audit.ROOT) else "masks/"+path.name
    audit.table(pack/"추가실험_실사용.csv",used)
    for split in ["train","val","test"]:
        rs=work.read(work.SPLITS/(split+".csv"))
        # 이전 운영 모델의 학습 목록과 이번 실험의 목록을 따로 보관합니다.
        audit.table(pack/("197_"+split+".csv"),[dict(jpg=Path(r["jpg"]).relative_to(audit.ROOT),
                    json=Path(r["json"]).relative_to(audit.ROOT),mask=Path(r["mask"]).relative_to(audit.ROOT),
                    provisional_group=r["provisional_group"]) for r in rs])
    (pack/"출처와_사용범위.md").write_text(
        "# RedBox 차선 데이터 명세\n\n한국지능정보사회진흥원 AI Hub 사업 결과물을 활용했습니다.\n\n"
        "- 197 차선·횡단보도 인지 영상 https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=197\n"
        "- 628 차로 위반 영상 https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=628\n"
        "- 이용정책 https://www.aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105\n\n"
        "197 운영 모델은 daylight 960장으로 학습하고 120장으로 검증했습니다. 나머지 120장은 테스트 보관 목록입니다. "
        "628 경량본은 기존 대용량 628의 일부입니다. 영상 ID가 달라도 촬영 시각이 90초 이내로 이어지거나 "
        "64×36 회색 축소 사진 평균 절대 차이가 8 이하이면 같은 묶음입니다. 실제 사용 파일은 추가실험_실사용.csv에 있습니다. "
        "628의 단일 실선 중심만 1이고 나머지는 255(무시)입니다. 197의 마스크는 배경 0, 차선 255입니다. "
        "마스크의 숫자 의미가 다르므로 각각의 로더로 읽습니다.\n\n"
        "원자료 제3자 제공 승인은 확인되지 않았습니다. ZIP은 상대경로 목록과 생성 코드, 검사 결과만 포함합니다. "
        "원자료는 공식 사이트에서 승인받아 확보하고 프로젝트에서 077을 실행하면 628 마스크가 생성됩니다.\n",encoding="utf-8")
    with ZipFile(folder/"제출용_데이터명세.zip","w",ZIP_DEFLATED) as z:
        for p in sorted(pack.iterdir()):
            z.write(p,p.name)
        for p in [Path(audit.__file__),Path(work.__file__),Path("convert_lane_masks_197.py"),audit.OUT/"audit.json"]:
            z.write(p,p.name)


if __name__=="__main__":
    main()

