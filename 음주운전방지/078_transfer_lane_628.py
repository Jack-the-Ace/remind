# 078  기존 197 모델에 628 단일 실선의 위치를 추가로 가르칩니다.
# 077의 manifest와 197의 학습 목록을 읽어 마지막 분류층만 조정합니다.
# 비교표와 별도 가중치를 만들어 운영 모델 선정에 사용합니다.
import csv
import importlib
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import torch
from torch.utils.data import DataLoader

from train_lane_197 import prepare, validation
from train_lane_smoke_197 import loss_fn, new_model

audit = importlib.import_module("077_audit_lane_628")
OUT, SIZE = audit.OUT, audit.SIZE
BASE = OUT.parent / "lane_transfer_197_highres/imagenet_v1_640x400_recalibrated.pt"
SPLITS = audit.ROOT / "lane_masks_197_final/splits"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def select(rows, split):
    # 긴 영상 하나가 학습을 지배하지 않도록 각 영상의 가운데 표본 한 장만 선택합니다.
    groups = defaultdict(list)
    for row in rows:
        if row["split"] == split and int(row["positive"]) > 0:
            groups[row["video_id"]].append(row)
    return [g[len(g)//2] for g in groups.values()]


def partial(rows):
    images, targets = [], []
    for r in rows:
        img = cv2.imdecode(np.frombuffer(Path(r["jpg"]).read_bytes(), np.uint8), 1)
        rgb = cv2.resize(img, SIZE, interpolation=cv2.INTER_AREA)[:, :, ::-1].copy()
        images.append(torch.from_numpy(rgb).permute(2, 0, 1).float()/127.5-1)
        mask = cv2.imdecode(np.frombuffer(Path(r["mask"]).read_bytes(), np.uint8), 0)
        targets.append(torch.from_numpy(mask == 1).unsqueeze(0))
    return torch.stack(images), torch.stack(targets)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    dest = args.output.resolve()
    dest.mkdir(exist_ok=False, parents=True)
    torch.manual_seed(628)
    torch.set_num_threads(3)
    rng = random.Random(628)
    cv2.setNumThreads(1)
    model = new_model("cuda")
    state = torch.load(BASE, weights_only=True, map_location="cpu")
    model.load_state_dict(state["model_state_dict"])
    # 기존 차선 특징과 누적 통계는 고정하고 마지막 1×1 합성곱만 업데이트합니다.
    model.eval().requires_grad_(False)
    head = model.classifier[-1].requires_grad_(True)
    opt = torch.optim.AdamW(head.parameters(), lr=.00015)
    rows = read(OUT/"manifest.csv")
    new = select(rows, "train")
    valid = select(rows, "val")
    replay = rng.sample(read(SPLITS/"train.csv"), len(new))
    for r in new + valid:
        r["dataset"] = "628"
    used = [dict(dataset=kind, split=split, jpg=r["jpg"], json=r["json"], mask=r["mask"])
            for kind, split, data in [("628","train",new),("628","val",valid),("197","train",replay),
                                      ("197","val",read(SPLITS/"val.csv"))] for r in data]
    audit.table(dest/"used.csv", used)
    x, y = partial(new)
    vx, vy = partial(valid)
    rx, ry = prepare(replay, SIZE).tensors
    batches = DataLoader(prepare(read(SPLITS/"val.csv"), SIZE), batch_size=4)
    logs = []
    start = time.perf_counter()

    @torch.no_grad()
    def measure(epoch, train_loss):
        stats, _ = validation(model, batches, "cuda")
        hit = sum(((model(a.cuda())["out"].cpu() >= 0) & b).sum().item()
                  for a,b in zip(vx.split(4),vy.split(4)))
        recall = hit / vy.sum().item()
        iou, dice = stats["lane_iou"], stats["lane_dice"]
        tp = dice*(stats["predicted_positive_pixels"]+stats["target_positive_pixels"])/2
        row = dict(epoch=epoch, train_loss=train_loss, val_loss=stats["val_loss"], iou=iou,
                   precision=tp/stats["predicted_positive_pixels"], recall=tp/stats["target_positive_pixels"],
                   f1=dice, recall628=recall, elapsed=time.perf_counter()-start)
        logs.append(row)
        audit.table(dest/"metrics.csv", logs)
        print(row, flush=True)
        return iou

    measure(0, None)
    best, best_epoch = -1, 0
    for epoch in range(1,11):
        order = torch.randperm(len(new))
        losses = []
        for idx in order.split(4):
            opt.zero_grad()
            both = torch.cat([rx[idx],x[idx]]).cuda()
            full, incomplete = model(both)["out"].chunk(2)
            # 628 미표시 픽셀은 무시합니다. 배경과 차선 폭은 197 정답에서 배웁니다.
            loss = loss_fn(full, ry[idx].cuda()) + .1*torch.nn.functional.softplus(-incomplete[y[idx].cuda()]).mean()
            loss.backward()
            opt.step()
            losses.append(loss.item())
        score = measure(epoch, float(np.mean(losses)))
        if score > best:
            best, best_epoch = score, epoch
            torch.save({**state, "model_state_dict":model.state_dict(), "epoch":epoch, "epochs":epoch,
                        "seed":628, "batchnorm":"frozen_from_197_recalibrated",
                        "parent":str(BASE), "experiment":"628 weak single-solid + 197 replay"}, dest/"best.pt")
        if epoch-best_epoch >= 3:
            break
    summary = dict(gpu=torch.cuda.get_device_name(), epochs=epoch,best_epoch=best_epoch,
                   train628=len(new),val628=len(valid),train197=len(replay),val197=120,
                   seconds=time.perf_counter()-start)
    (dest/"run.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    fig, axes = plt.subplots(1,2,figsize=(10,4))
    for ax, keys in zip(axes,[["train_loss","val_loss"],["iou","precision","recall","recall628"]]):
        for k in keys:
            ax.plot([r["epoch"] for r in logs],[r[k] for r in logs],label=k,marker=".")
        ax.set_xlabel("epoch (0 = baseline)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(dest/"training.png")


if __name__ == "__main__":
    main()

