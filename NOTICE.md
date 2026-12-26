# NOTICE

Stippla Retouch (part of Stippla Studio) is free software under the GNU General Public
License v3.0 or later. See LICENSE.

Copyright (C) 2026 Stippla Studio

It runs on and redistributes:
- **Krita** 6.0.5 - https://krita.org - GPL-3.0-or-later. Source: https://download.kde.org/stable/krita/6.0.5/krita-6.0.5.1.tar.xz
- **Generative AI for Krita** 2.0.1 by Acly - https://github.com/Acly/krita-ai-diffusion - GPL-3.0
  - contains **websockets** - https://github.com/python-websockets/websockets - BSD-3-Clause, (c) Aymeric Augustin and contributors
- **Krita Vision Tools** 3.0.0 by Acly - https://github.com/Acly/krita-vision-tools - GPL-3.0. It contains:
  - **vision.cpp** by Acly - https://github.com/Acly/vision.cpp - MIT
  - **ggml** - https://github.com/ggml-org/ggml - MIT, (c) 2023-2026 The ggml authors
  - **LLVM OpenMP runtime** (libomp) - https://openmp.llvm.org - Apache-2.0 WITH LLVM-exception
  - model **MobileSAM** - https://github.com/ChaoningZhang/MobileSAM - Apache-2.0
  - model **BiRefNet** - https://github.com/ZhengPeng7/BiRefNet - MIT
  - model **MI-GAN** - https://github.com/Picsart-AI-Research/MI-GAN - MIT, (c) 2024 Picsart AI Research (PAIR)

Krita's own package brings Qt, PyQt6, Python and other libraries; their licence texts are inside it. setup.ps1 downloads all of these from
their makers; only the offline package contains the three downloads, unchanged.

The letters in the Stippla logos are drawn with **Unbounded** (https://github.com/googlefonts/unbounded, SIL OFL 1.1).
Only finished pictures are included, not the font. ComfyUI and its AI models are not included.

Some of our line icons are adapted from, or closely follow, **Feather** (https://github.com/feathericons/feather, MIT),
**Lucide** (https://github.com/lucide-icons/lucide, ISC) and **Tabler Icons** (https://github.com/tabler/tabler-icons, MIT). Their copyright
notices and licence texts are in src/pykrita/stippla_retouch/icons/NOTICE.txt.

The program code is unmodified. Changed on 2026-12-22 and 2026-12-23 in the Krita copy: the display names of three shortcut schemes, three
input profiles and one German plugin title (scripts/labels.ps1); StipplaRetouch.exe is krita.exe with our icon and name (scripts/brand.ps1);
the names of some blend modes, brush texture modes, file types and related texts in the English, Turkish and German
translation catalogs, and a file type list for Qt (scripts/names.ps1, config/names.json, config/mime).

"Krita" is a trademark of the KDE e.V.; Stippla Retouch is not affiliated with or endorsed by KDE.
The shortcuts and layout follow a familiar image-editor workflow. Other product and company names belong to their owners;
they appear in the source only where a file format, a colour profile or a text of Krita has to be recognised by its name.
