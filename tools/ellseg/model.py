"""DenseElNet, the network behind EllSeg (inference only).

Trimmed from models/RITnet_v3.py and utils.py of https://github.com/RSKothari/EllSeg
(commit 8f1ea13). Module and attribute names are kept identical so the published
checkpoints load with strict=True; the training losses and dataset-ID head are dropped.

Original code: MIT License, Copyright (c) 2021 Rakshit Kothari, Aayush Chaudhary,
Reynold Bailey, Jeff Pelz, and Gabriel Diaz. The full notice is in LICENSE (this directory).
"""

from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# The regression head's linear layer is sized for this input, so it is fixed.
INPUT_HW = (240, 320)


def get_sizes(chz: int, growth: float, blks: int = 4) -> dict:
    enc_inter = np.array([chz * (i + 1) for i in range(blks)])
    enc_op = np.array([int(growth * chz * (i + 1)) for i in range(blks)])
    enc_ip = np.array([chz] + [int(growth * chz * (i + 1)) for i in range(blks - 1)])
    return {
        "enc": {"inter": enc_inter, "ip": enc_ip, "op": enc_op},
        "dec": {
            "skip": enc_ip[::-1] + enc_inter[::-1],
            "ip": enc_op[::-1],
            "op": np.append(enc_op[::-1][1:], chz),
        },
    }


class convBlock(nn.Module):
    def __init__(self, in_c, inter_c, out_c, actfunc):
        super().__init__()
        self.conv1 = nn.Conv2d(in_c, inter_c, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(inter_c, out_c, kernel_size=3, padding=1)
        self.actfunc = actfunc
        self.bn = nn.BatchNorm2d(num_features=out_c)

    def forward(self, x):
        x = self.actfunc(self.conv1(x))
        x = self.actfunc(self.conv2(x))
        return self.bn(x)


class Transition_down(nn.Module):
    def __init__(self, in_c, out_c, down_size, norm, actfunc):
        super().__init__()
        self.conv = nn.Conv2d(in_c, out_c, kernel_size=1, padding=0)
        self.max_pool = nn.AvgPool2d(kernel_size=down_size) if down_size else None
        self.norm = norm(num_features=in_c)
        self.actfunc = actfunc

    def forward(self, x):
        x = self.conv(self.actfunc(self.norm(x)))
        return self.max_pool(x) if self.max_pool is not None else x


class DenseNet2D_down_block(nn.Module):
    def __init__(self, in_c, inter_c, op_c, down_size, norm, actfunc):
        super().__init__()
        self.conv1 = nn.Conv2d(in_c, inter_c, kernel_size=3, padding=1)
        self.conv21 = nn.Conv2d(in_c + inter_c, inter_c, kernel_size=1, padding=0)
        self.conv22 = nn.Conv2d(inter_c, inter_c, kernel_size=3, padding=1)
        self.conv31 = nn.Conv2d(in_c + 2 * inter_c, inter_c, kernel_size=1, padding=0)
        self.conv32 = nn.Conv2d(inter_c, inter_c, kernel_size=3, padding=1)
        self.actfunc = actfunc
        self.bn = norm(num_features=in_c)
        self.TD = Transition_down(inter_c + in_c, op_c, down_size, norm, actfunc)

    def forward(self, x):
        x1 = self.actfunc(self.conv1(self.bn(x)))
        x21 = torch.cat([x, x1], dim=1)
        x22 = self.actfunc(self.conv22(self.conv21(x21)))
        x31 = torch.cat([x21, x22], dim=1)
        out = self.actfunc(self.conv32(self.conv31(x31)))
        out = torch.cat([out, x], dim=1)
        return out, self.TD(out)


class DenseNet2D_up_block(nn.Module):
    def __init__(self, skip_c, in_c, out_c, up_stride, actfunc):
        super().__init__()
        self.conv11 = nn.Conv2d(skip_c + in_c, out_c, kernel_size=1, padding=0)
        self.conv12 = nn.Conv2d(out_c, out_c, kernel_size=3, padding=1)
        self.conv21 = nn.Conv2d(skip_c + in_c + out_c, out_c, kernel_size=1, padding=0)
        self.conv22 = nn.Conv2d(out_c, out_c, kernel_size=3, padding=1)
        self.actfunc = actfunc
        self.up_stride = up_stride

    def forward(self, prev_feature_map, x):
        x = F.interpolate(x, mode="bilinear", align_corners=False, scale_factor=self.up_stride)
        x = torch.cat([x, prev_feature_map], dim=1)
        x1 = self.actfunc(self.conv12(self.conv11(x)))
        x21 = torch.cat([x, x1], dim=1)
        return self.actfunc(self.conv22(self.conv21(x21)))


class DenseNet_encoder(nn.Module):
    def __init__(self, chz, growth, actfunc, norm):
        super().__init__()
        s = get_sizes(chz, growth)
        inter, op, ip = s["enc"]["inter"], s["enc"]["op"], s["enc"]["ip"]
        self.head = convBlock(in_c=1, inter_c=chz, out_c=chz, actfunc=actfunc)
        self.down_block1 = DenseNet2D_down_block(ip[0], inter[0], op[0], 2, norm, actfunc)
        self.down_block2 = DenseNet2D_down_block(ip[1], inter[1], op[1], 2, norm, actfunc)
        self.down_block3 = DenseNet2D_down_block(ip[2], inter[2], op[2], 2, norm, actfunc)
        self.down_block4 = DenseNet2D_down_block(ip[3], inter[3], op[3], 2, norm, actfunc)
        self.bottleneck = DenseNet2D_down_block(op[3], inter[3], op[3], 0, norm, actfunc)

    def forward(self, x):
        x = self.head(x)
        skip_1, x = self.down_block1(x)
        skip_2, x = self.down_block2(x)
        skip_3, x = self.down_block3(x)
        skip_4, x = self.down_block4(x)
        _, x = self.bottleneck(x)
        return skip_4, skip_3, skip_2, skip_1, x


class DenseNet_decoder(nn.Module):
    def __init__(self, chz, out_c, growth, actfunc):
        super().__init__()
        s = get_sizes(chz, growth)
        skip, ip, op = s["dec"]["skip"], s["dec"]["ip"], s["dec"]["op"]
        self.up_block4 = DenseNet2D_up_block(skip[0], ip[0], op[0], 2, actfunc)
        self.up_block3 = DenseNet2D_up_block(skip[1], ip[1], op[1], 2, actfunc)
        self.up_block2 = DenseNet2D_up_block(skip[2], ip[2], op[2], 2, actfunc)
        self.up_block1 = DenseNet2D_up_block(skip[3], ip[3], op[3], 2, actfunc)
        self.final = convBlock(chz, chz, out_c, actfunc)

    def forward(self, skip4, skip3, skip2, skip1, x):
        x = self.up_block4(skip4, x)
        x = self.up_block3(skip3, x)
        x = self.up_block2(skip2, x)
        x = self.up_block1(skip1, x)
        return self.final(x)


class regressionModule(nn.Module):
    """Regresses 10 normalised ellipse parameters from the bottleneck.

    Output layout (despite the upstream variable names, training puts the iris first):
    [0:2] iris centre, [2:4] iris semi-axes, [4] iris angle,
    [5:7] pupil centre, [7:9] pupil semi-axes, [9] pupil angle.
    Centres are in [-1, 1], axes in (0, 1) as fractions of half the width/height.
    """

    def __init__(self, sizes):
        super().__init__()
        in_c = sizes["enc"]["op"][-1]
        self.max_pool = nn.AvgPool2d(kernel_size=2)
        self.c1 = nn.Conv2d(in_c, 128, bias=True, kernel_size=(2, 3))
        self.c2 = nn.Conv2d(128, 128, bias=True, kernel_size=3)
        self.c3 = nn.Conv2d(128, 32, kernel_size=3, bias=False)
        self.l1 = nn.Linear(32 * 3 * 5, 256, bias=True)
        self.l2 = nn.Linear(256, 10, bias=True)

    def forward(self, x):
        B = x.shape[0]
        x = F.leaky_relu(self.c1(x))
        x = self.max_pool(x)
        x = F.leaky_relu(self.c2(x))
        x = F.leaky_relu(self.c3(x))
        x = self.l2(torch.selu(self.l1(x.reshape(B, -1))))
        return torch.cat(
            [
                torch.tanh(x[:, 0:2]),
                torch.sigmoid(x[:, 2:4]),
                x[:, 4:5],
                torch.tanh(x[:, 5:7]),
                torch.sigmoid(x[:, 7:9]),
                x[:, 9:10],
            ],
            dim=1,
        )


class DenseElNet(nn.Module):
    """EllSeg's DenseNet2D (ritnet_v3) with default hyper-parameters."""

    def __init__(self, chz: int = 32, growth: float = 1.2):
        super().__init__()
        actfunc = F.leaky_relu
        self.sizes = get_sizes(chz, growth)
        self.enc = DenseNet_encoder(chz, growth, actfunc, nn.InstanceNorm2d)
        self.dec = DenseNet_decoder(chz, 3, growth, actfunc)
        self.elReg = regressionModule(self.sizes)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """x: [B, 1, 240, 320] z-scored image -> (seg logits [B, 3, 240, 320], ellipses [B, 10])."""
        x4, x3, x2, x1, x = self.enc(x)
        return self.dec(x4, x3, x2, x1, x), self.elReg(x)
