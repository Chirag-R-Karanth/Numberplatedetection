import os
import shutil
import sys
import unittest
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"python"))
from pipeline import matlab_enhance, read_image
from anpr import recognize, stretch


@unittest.skipUnless(os.getenv("MATLAB_EXECUTABLE") or shutil.which("matlab"),
                     "MATLAB executable unavailable")
class MatlabIntegration(unittest.TestCase):
    def test_matlab_preprocessing_and_recognition(self):
        image=read_image((ROOT/"shared/fixtures/night.png").read_bytes())
        g=matlab_enhance(image)
        want=stretch(np.asarray(ImageOps.grayscale(image),dtype=float)/255)
        np.testing.assert_allclose(g,want,atol=1/65535)
        r,_=recognize(image,enhanced=g)
        self.assertEqual(r["text"],"MH12AB5678")
