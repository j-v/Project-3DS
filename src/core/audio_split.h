/*
    Copyright 2026 Project 3DS contributors

    SPDX-License-Identifier: GPL-3.0-or-later
    This file is licensed under the GNU General Public License, version 3 or
    later. It is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
    FITNESS FOR A PARTICULAR PURPOSE. See LICENSE for the full licence text.
*/

#ifndef P3DS_AUDIO_SPLIT_H
#define P3DS_AUDIO_SPLIT_H

#include <cstdint>

namespace p3ds {

/**
 * The result of splitting a block of decoded samples.
 *
 * Quadraphonic files have two independent stereo pairs: the instrumental in
 * the first two channels and the vocals in the last two. They both go to the
 * DSP and are mixed by its hardware mixer, so nothing is summed or clamped
 * here. Two-channel files are the only fallback and feed the first channel
 * only; any other channel count is refused.
 */
enum AudioSplit
{
    /** The channel count is unsupported; nothing was written. */
    AudioSplitInvalid = 0,

    /** A single stereo output; the second one is left untouched. */
    AudioSplitSingle = 1,

    /** Two stereo outputs, each the exact samples of one input pair. */
    AudioSplitDual = 2
};

/**
 * Converts interleaved samples into the stereo outputs of the engine.
 *
 * Four-channel input is split into two stereo pairs without any arithmetic:
 * the first channel pair becomes the instrumental and the second becomes the
 * vocals. Two-channel input is copied straight to the instrumental output.
 * Any other channel count, including mono, is refused and the outputs are
 * left untouched.
 *
 * @param source        interleaved samples, channels * frames long
 * @param frames        how many sample frames the block has
 * @param channels      how many channels each sample frame has
 * @param instrumental  the first stereo output, frames * 2 samples
 * @param vocals        the second stereo output for quad, or null
 * @return the split performed, or AudioSplitInvalid for an unsupported count
 */
AudioSplit splitAudio(const int16_t *source, uint32_t frames, int channels,
                      int16_t *instrumental, int16_t *vocals);

} // namespace p3ds

#endif // P3DS_AUDIO_SPLIT_H
