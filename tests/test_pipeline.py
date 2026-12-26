import json
import sys
import subprocess
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"python"))
from anpr import recognize, stretch
from pipeline import process_file, process_image, read_image


class PipelineTests(unittest.TestCase):
    def test_folder_job_and_idempotency(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = ROOT/"shared/fixtures/day.png"
            output, result = process_file(path, Path(tmp), backend="python")
            self.assertEqual(result["text"],"KA05KE1234")
            self.assertEqual(result["backend"],"python")
            self.assertEqual(result["recognition"],"python")
            for name in ("annotated.png", "pipeline.png", "enhanced.png", "result.json"):
                self.assertTrue((output/name).is_file())
            self.assertEqual(process_file(path, Path(tmp), backend="python"),(output,result))
            self.assertEqual(json.loads((output/"result.json").read_text()), result)

    def test_hybrid_handoff(self):
        # Mock only the external MATLAB stage; prove its pixels are actually consumed.
        image = read_image((ROOT/"shared/fixtures/night.png").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            correct = stretch(np.asarray(ImageOps.grayscale(image),dtype=float)/255)
            with patch("pipeline.matlab_enhance",return_value=correct) as stage:
                r = process_image(image,root/"hybrid",backend="matlab")
                stage.assert_called_once()
                self.assertEqual(r["text"],"MH12AB5678")
            with patch("pipeline.matlab_enhance",return_value=np.zeros(correct.shape)):
                r = process_image(image,root/"blank",backend="matlab")
                self.assertEqual(r["status"],"not_found")

    def test_reject_invalid_enhancement(self):
        with self.assertRaises(ValueError):
            recognize(Image.new("RGB",(100,100)),enhanced=np.zeros((1,1)))

    def test_folder_watcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); inbox=root/"inbox"; inbox.mkdir()
            proc=subprocess.Popen([sys.executable,str(ROOT/"python/pipeline.py"),"watch",
                                   "--workspace",str(root),"--backend","python"],
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                p=inbox/"night.png"
                temp=inbox/".night.png.part"
                temp.write_bytes((ROOT/"shared/fixtures/night.png").read_bytes())
                temp.rename(p)
                deadline=time.monotonic()+20
                result_files=[]
                while time.monotonic()<deadline:
                    result_files=list((root/"results").glob("*/result.json"))
                    if result_files:
                        break
                    time.sleep(.2)
                self.assertEqual(len(result_files),1)
                self.assertEqual(json.loads(result_files[0].read_text())["text"],"MH12AB5678")
                self.assertTrue(p.exists(),"Watcher must preserve source")
                time.sleep(1.2)
                self.assertEqual(len(list((root/"results").glob("*/result.json"))),1)
            finally:
                proc.terminate()
                proc.wait(timeout=5)

    def test_invalid_upload(self):
        with self.assertRaises(Exception):
            read_image(b"not an image")


if __name__=="__main__":
    unittest.main()
