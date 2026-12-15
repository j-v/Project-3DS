/*
    Copyright 2026 Project 3DS contributors

    SPDX-License-Identifier: GPL-3.0-or-later
    This file is licensed under the GNU General Public License, version 3 or
    later. It is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
    FITNESS FOR A PARTICULAR PURPOSE. See LICENSE for the full licence text.
*/

#include "audio_split.h"

namespace p3ds {

AudioSplit splitAudio(const int16_t *source, uint32_t frames, int channels,
                      int16_t *instrumental, int16_t *vocals)
{
    // The quadraphonic files of the game carry the instrumental in the first
    // stereo pair and the vocals in the second one, so the DSP can mix them
    // instead of the software summing the pairs together
    if (channels == 4 && vocals)
    {
        for (uint32_t i = 0; i < frames; i++)
        {
            instrumental[i * 2] = source[i * 4];
            instrumental[i * 2 + 1] = source[i * 4 + 1];
            vocals[i * 2] = source[i * 4 + 2];
            vocals[i * 2 + 1] = source[i * 4 + 3];
        }

        return AudioSplitDual;
    }

    // Stereo is the only fallback: it feeds the first channel on its own
    if (channels == 2)
    {
        for (uint32_t i = 0; i < frames; i++)
        {
            instrumental[i * 2] = source[i * 2];
            instrumental[i * 2 + 1] = source[i * 2 + 1];
        }

        return AudioSplitSingle;
    }

    return AudioSplitInvalid;
}

} // namespace p3ds
