/*
    Copyright 2026 Project 3DS contributors

    SPDX-License-Identifier: GPL-3.0-or-later
    This file is licensed under the GNU General Public License, version 3 or
    later. It is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
    FITNESS FOR A PARTICULAR PURPOSE. See LICENSE for the full licence text.
*/

#include "test_framework.h"

#include "core/audio_split.h"

using namespace p3ds;

TEST(audio_split_quad_keeps_the_two_stereo_pairs_apart)
{
    // The first pair is the instrumental and the second one the vocals: the
    // split must copy them, never sum them, because the DSP mixes them
    const int16_t source[] = {
        100, 200, 300, 400,
        -100, -200, -300, -400
    };
    int16_t instrumental[4] = { 0 };
    int16_t vocals[4] = { 0 };

    CHECK_EQ(splitAudio(source, 2, 4, instrumental, vocals), AudioSplitDual);

    CHECK_EQ(instrumental[0], 100);
    CHECK_EQ(instrumental[1], 200);
    CHECK_EQ(instrumental[2], -100);
    CHECK_EQ(instrumental[3], -200);

    CHECK_EQ(vocals[0], 300);
    CHECK_EQ(vocals[1], 400);
    CHECK_EQ(vocals[2], -300);
    CHECK_EQ(vocals[3], -400);
}

TEST(audio_split_quad_does_not_clamp_a_single_pair)
{
    // A pair that would overflow when summed is still copied exactly, so the
    // only saturation happens in the final DSP mix
    const int16_t source[] = {
        32767, -32768, 32767, -32768,
        32767, -32768, 32767, -32768
    };
    int16_t instrumental[4] = { 0 };
    int16_t vocals[4] = { 0 };

    CHECK_EQ(splitAudio(source, 2, 4, instrumental, vocals), AudioSplitDual);

    for (int i = 0; i < 2; i++)
    {
        CHECK_EQ(instrumental[i * 2], 32767);
        CHECK_EQ(instrumental[i * 2 + 1], -32768);
        CHECK_EQ(vocals[i * 2], 32767);
        CHECK_EQ(vocals[i * 2 + 1], -32768);
    }
}

TEST(audio_split_stereo_is_a_copy_of_the_only_pair)
{
    const int16_t source[] = { 1000, -1000, 2000, -2000 };
    int16_t instrumental[4] = { 0 };
    int16_t vocals[4] = { 7, 7, 7, 7 };

    CHECK_EQ(splitAudio(source, 2, 2, instrumental, vocals), AudioSplitSingle);

    CHECK_EQ(instrumental[0], 1000);
    CHECK_EQ(instrumental[1], -1000);
    CHECK_EQ(instrumental[2], 2000);
    CHECK_EQ(instrumental[3], -2000);

    // An idle second output is never written
    for (int i = 0; i < 4; i++)
        CHECK_EQ(vocals[i], 7);
}

TEST(audio_split_refuses_every_other_channel_count)
{
    // Mono, three channels and surround layouts are not supported any more:
    // the split must report them as invalid and leave the outputs untouched
    const int counts[] = { 0, 1, 3, 5, 6, 8 };

    for (size_t c = 0; c < sizeof(counts) / sizeof(counts[0]); c++)
    {
        const int channels = counts[c];
        int16_t source[8 * 2] = { 0 };
        int16_t instrumental[4] = { 11, 11, 11, 11 };
        int16_t vocals[4] = { 7, 7, 7, 7 };

        CHECK_EQ(splitAudio(source, 2, channels, instrumental, vocals), AudioSplitInvalid);

        for (int i = 0; i < 4; i++)
        {
            CHECK_EQ(instrumental[i], 11);
            CHECK_EQ(vocals[i], 7);
        }
    }
}
