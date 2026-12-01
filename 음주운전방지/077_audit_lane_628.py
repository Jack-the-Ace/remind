# 077  경량 628의 부분 라벨을 검사하고 학습에 쓸 중심 픽셀을 준비합니다.
# JPG·JSON을 원본 영상 ID로 묶습니다. 단일 실선 외의 좌표는 학습에서 제외합니다.
# 결과 manifest와 640×400 마스크를 078 추가 학습에서 읽습니다.
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

ROOT = Path.home() / "Desktop" / "RedBox데이터셋"
OUT = Path(__file__).resolve().parent / "output/lane_628_light_review"
SIZE = (640, 400)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def table(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    root, = ROOT.glob("dataSetSn_628_light*")
    large, = ROOT.glob("dataSetSn_628 (*")
    (OUT / "masks").mkdir(parents=True, exist_ok=True)
    images = defaultdict(list)
    for path in root.rglob("*.jpg"):
        images[path.name].append(path)
    labels = sorted(root.rglob("*.json"))
    counts, objects, sizes, hashes = Counter(), Counter(), Counter(), Counter()
    rows, issues, previews = [], [], []
    label_names = Counter()
    for path in labels:
        try:
            info = json.loads(path.read_text(encoding="utf-8-sig"))["data_set_info"]
            label_names[Path(info["sourceValue"]).name] += 1
        except (ValueError, KeyError) as error:
            issues.append(dict(path=str(path), reason=str(error)))
    for path in labels:
        try:
            data = path.read_bytes()
            info = json.loads(data)["data_set_info"]
            name = Path(info["sourceValue"]).name
            if len(images[name]) != 1 or label_names[name] != 1:
                raise ValueError("짝 누락 또는 이름 중복")
            jpg, = images[name]
            raw = jpg.read_bytes()
            img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            if img is None or not raw.endswith(b"\xff\xd9"):
                raise ValueError("JPEG 디코딩 또는 종결 표식 오류")
            h, w = img.shape[:2]
            sizes[f"{w}x{h}"] += 1
            sha = digest(raw)
            hashes[sha] += 1
            old = large / jpg.parent.name / name
            for kind, original, content in (("jpg", old, raw), ("json", old.with_suffix(".json"), data)):
                if original.is_file() and digest(original.read_bytes()) == digest(content):
                    counts["large_identical_" + kind] += 1
            mask = np.full(SIZE[::-1], 255, np.uint8)
            ids, kinds, attributes = set(), [], []
            for item in info["data"]:
                v = item["value"]
                ids.add(v["metainfo"]["video_id"])
                attr = v["object_Label"]
                key = v["extra"]["value"]
                points = np.array([(p["x"], p["y"]) for p in v["points"]])
                if (not np.isfinite(points).all() or np.any(points < 0)
                        or np.any(points > [w, h]) or len(points) < 3):
                    raise ValueError("다각형 좌표 오류")
                if key == "vehicle":
                    attributes.append(attr["vehicle_attribute"])
                    objects["vehicle/" + attributes[-1]] += 1
                    continue
                if key != "lane":
                    continue
                kind = attr["lane_type"] + "/" + attr["lane_attribute"]
                kinds.append(kind)
                objects[kind] += 1
                # 겹실선 사이 빈 공간을 양성으로 칠하지 않습니다. 단일 실선의 내부만 봅니다.
                if v["annotation"] != "POLYGONS" or attr["lane_attribute"] != "single_solid":
                    continue
                region = np.zeros_like(mask)
                pts = np.rint(points * np.array(SIZE) / [w, h]).astype(np.int32)
                cv2.fillPoly(region, [pts], 1)
                for y in np.flatnonzero(region.any(axis=1)):
                    xs = np.flatnonzero(region[y])
                    if xs[-1] - xs[0] + 1 == len(xs):
                        mask[y, xs[len(xs)//2]] = 1
            if len(ids) != 1:
                raise ValueError("영상 ID 불명확")
            hhmmss=v["metainfo"]["time_info"]
            sec=int(hhmmss[:2])*3600+int(hhmmss[2:4])*60+int(hhmmss[4:6])
            small=cv2.resize(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(64,36),interpolation=cv2.INTER_AREA)
            mpath = OUT / "masks" / (jpg.stem + ".png")
            positive = int((mask == 1).sum())
            if positive:
                mpath.write_bytes(cv2.imencode(".png", mask)[1].tobytes())
            previews.append(small)
            rows.append(dict(jpg=str(jpg), json=str(path), video_id=ids.pop(), second=sec, sha256=sha,
                             lane=";".join(kinds), vehicle=";".join(attributes),
                             positive=positive, mask=str(mpath) if positive else "", split=""))
        except (KeyError, ValueError, OSError, TypeError) as error:
            issues.append(dict(path=str(path), reason=str(error)))
    for name, paths in images.items():
        if not label_names[name]:
            issues.extend(dict(path=str(p), reason="JSON 없음") for p in paths)
    # 같은 영상 ID와 중복 사진은 분할 사이에 섞이지 않게 합니다.
    # 번호가 달라도 같은 촬영이 이어집니다. 시간대가 겹치거나 화면이 매우 비슷하면 한 묶음입니다.
    # 날짜가 없으므로 다른 날의 유사 구간도 보수적으로 합칩니다.
    parent={r["video_id"]:r["video_id"] for r in rows}
    def leader(k):
        while parent[k]!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k
    def merge(a,b):
        a,b=sorted([leader(a),leader(b)])
        parent[b]=a
    by_time=sorted(rows,key=lambda r:r["second"])
    for a,b in zip(by_time,by_time[1:]):
        if b["second"]-a["second"]<=90:
            merge(a["video_id"],b["video_id"])
    thumbs=np.asarray(previews,dtype=np.int16)
    for i,r in enumerate(rows):
        if i:
            difference=np.abs(thumbs[:i]-thumbs[i]).mean(axis=(1,2))
            for j in np.flatnonzero(difference<=8):
                merge(r["video_id"],rows[j]["video_id"])
    for r in rows:
        r["capture_group"]=leader(r["video_id"])
    groups = sorted({r["capture_group"] for r in rows if hashes[r["sha256"]] == 1})
    random.Random(628).shuffle(groups)
    for r in rows:
        if hashes[r["sha256"]] > 1:
            r["split"] = "excluded_duplicate"
        else:
            i = groups.index(r["capture_group"])
            r["split"] = "train" if i < round(.8*len(groups)) else "val" if i < round(.9*len(groups)) else "test"
    table(OUT / "manifest.csv", rows)
    summary = dict(jpg=sum(map(len, images.values())), json=len(labels),
                   jpg_bytes=sum(p.stat().st_size for ps in images.values() for p in ps),
                   json_bytes=sum(p.stat().st_size for p in labels), duplicates=sum(n-1 for n in hashes.values()),
                   video_ids=len(parent), capture_groups=len(groups), resolution=sizes, labels=objects, comparisons=counts, issues=issues,
                   split=Counter(r["split"] for r in rows),
                   usable=Counter(r["split"] for r in rows if r["positive"]))
    (OUT / "audit.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()

