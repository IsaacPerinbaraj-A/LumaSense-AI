"""L2CS-Net: building the network, preparing a face, decoding a gaze angle.

PROVENANCE
----------
Derived from https://github.com/Ahmednull/L2CS-Net (``l2cs/utils.py`` and
``l2cs/pipeline.py``, branch ``main``). Upstream states the MIT licence; that
has not been reviewed by anyone qualified to clear it.

WHAT WAS TAKEN, AND WHAT WAS NOT
--------------------------------
Taken verbatim, because these values decide whether the published weights mean
anything at all:

* the ResNet-50 configuration ``Bottleneck, [3, 4, 6, 3]`` with **90 bins**;
* the preprocessing — crop to 224x224, resize to **448**, ImageNet
  normalisation with mean ``[0.485, 0.456, 0.406]`` and std
  ``[0.229, 0.224, 0.225]``;
* the decode — softmax over the bins, ``sum(p * index) * 4 - 180`` for degrees,
  then radians.

Get any of those subtly wrong and the model still loads and still returns
numbers. They are simply the wrong numbers, in a stage whose output feeds a
clinical rating.

**Upstream's ``Pipeline`` was deliberately not taken.** It runs RetinaFace to
find a face, which would mean vendoring a second detector and its weights, and
running a second face detector per frame when MediaPipe is already a dependency
of this pipeline and already locates faces. So this module ends at "given a
face crop, return a gaze angle", and ``real/gaze.py`` supplies the crop.

That is a behavioural deviation from the published L2CS pipeline — a different
face detector produces slightly different crops, and therefore slightly
different angles — and it belongs in the deviation register with the rest.
"""

from .model import L2CS

__all__ = ["L2CS", "GAZE_BINS", "build_resnet50", "decode_gaze", "prepare_face"]

#: Bins the published checkpoint was trained with. Not a tunable.
GAZE_BINS = 90

#: What the face crop is resized to before normalisation. Upstream crops to
#: 224x224 and then resizes to 448; both steps are reproduced.
FACE_CROP_PX = 224
MODEL_INPUT_PX = 448

#: ImageNet statistics, as upstream.
NORM_MEAN = [0.485, 0.456, 0.406]
NORM_STD = [0.229, 0.224, 0.225]


def build_resnet50():
    """Build the ResNet-50 variant the published weights were trained for.

    Returns:
        An untrained :class:`L2CS`, ready for ``load_state_dict``.
    """
    import torchvision

    return L2CS(torchvision.models.resnet.Bottleneck, [3, 4, 6, 3], GAZE_BINS)


def prepare_face(face_bgr, device):
    """Turn one BGR face crop into the tensor the network expects.

    Args:
        face_bgr: an ``H x W x 3`` BGR image, as OpenCV produces.
        device: the torch device to place the tensor on.

    Returns:
        A ``1 x 3 x 448 x 448`` normalised tensor.
    """
    import cv2
    import torch
    from torchvision import transforms

    rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
    rgb = cv2.resize(rgb, (FACE_CROP_PX, FACE_CROP_PX))

    prepare = transforms.Compose(
        [
            transforms.ToPILImage(),
            transforms.Resize(MODEL_INPUT_PX),
            transforms.ToTensor(),
            transforms.Normalize(mean=NORM_MEAN, std=NORM_STD),
        ]
    )
    tensor = prepare(rgb).to(device)
    if len(tensor.shape) == 3:
        tensor = tensor.unsqueeze(0)
    return tensor


def decode_gaze(yaw_logits, pitch_logits, device):
    """Turn the network's two bin distributions into radians.

    The published decode: softmax over the bins, then the expectation over bin
    index scaled by 4 and shifted by -180 to give degrees, then radians.

    Args:
        yaw_logits: the yaw head's output.
        pitch_logits: the pitch head's output.
        device: the torch device the index tensor is built on.

    Returns:
        A ``(yaw_radians, pitch_radians)`` pair of floats.
    """
    import math

    import torch
    import torch.nn as nn

    softmax = nn.Softmax(dim=1)
    index = torch.arange(GAZE_BINS, dtype=torch.float32, device=device)

    yaw_deg = torch.sum(softmax(yaw_logits).data * index, dim=1) * 4 - 180
    pitch_deg = torch.sum(softmax(pitch_logits).data * index, dim=1) * 4 - 180

    return (
        float(yaw_deg[0].item()) * math.pi / 180.0,
        float(pitch_deg[0].item()) * math.pi / 180.0,
    )
