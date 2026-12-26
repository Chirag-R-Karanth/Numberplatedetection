"""Regression tests and benchmark on the shared synthetic fixture manifest."""
import csv
import unittest
from pathlib import Path
from PIL import Image
import numpy as np
from anpr import ROOT, recognize, load_templates, normalize


def iou(a, b):
    inter = max(0, min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    area = lambda q: (q[2]-q[0])*(q[3]-q[1])
    return inter/(area(a)+area(b)-inter)


def evaluate():
    bank=load_templates()
    rows=[]
    with (ROOT/"shared/fixtures/manifest.csv").open(newline="") as f:
        for case in csv.DictReader(f):
            with Image.open(ROOT/"shared/fixtures"/case["file"]) as image:
                result,_=recognize(image,bank)
            expected=case["expected"]
            truth=[int(case[k]) for k in ("x0","y0","x1","y1")] if expected else None
            overlap=iou(result["bbox_xyxy"],truth) if truth and result["bbox_xyxy"] else None
            rows.append(dict(file=case["file"],expected=expected,predicted=result["text"],
                             status=result["status"],iou=overlap,
                             exact=result["text"]==expected and (result["status"]=="recognized" if expected else result["status"]=="not_found"),
                             similarity=result["mean_similarity"],elapsed_ms=result["elapsed_ms"]))
    return rows


class RecognitionTests(unittest.TestCase):
    def test_fixture_regression(self):
        for row in evaluate():
            with self.subTest(file=row["file"]):
                self.assertTrue(row["exact"],row)
                if row["expected"]:
                    self.assertGreaterEqual(row["iou"],.8)

    def test_blank(self):
        result,_=recognize(Image.new("L",(300,200),0))
        self.assertEqual(result["status"],"not_found")

    def test_glyph_normalization(self):
        a=np.zeros((12,20),bool); a[2:10,5:7]=True
        self.assertTrue(normalize(a).all())

    def test_bank(self):
        labels,bank=load_templates()
        self.assertEqual(set(labels),set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"))
        self.assertEqual(bank.shape[1],384)


if __name__ == "__main__":
    unittest.main()
