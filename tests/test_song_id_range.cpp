/*
    Copyright 2026 Project 3DS contributors

    SPDX-License-Identifier: GPL-3.0-or-later
    This file is licensed under the GNU General Public License, version 3 or
    later. It is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
    FITNESS FOR A PARTICULAR PURPOSE. See LICENSE for the full licence text.
*/

#include "test_framework.h"

#include "core/song_database.h"

using namespace p3ds;

// Song IDs are zero-padded and not limited to three digits. The older games
// use IDs like pv_001, while newer charts also use four-digit IDs such as
// pv_2739. These tests cover both widths.

TEST(chart_files_with_three_digit_ids_are_listed)
{
    SongDatabase database;
    database.addChartFileName("pv_001_easy.dsc");
    database.addChartFileName("pv_999_easy.dsc");

    const std::vector<std::string> &charts = database.charts(0);
    CHECK_EQ(charts.size(), 2u);

    if (charts.size() == 2)
    {
        CHECK_EQ(charts[0], std::string("001"));
        CHECK_EQ(charts[1], std::string("999"));
    }
}

TEST(chart_files_with_ids_above_999_are_listed)
{
    SongDatabase database;
    database.addChartFileName("pv_1000_easy.dsc");
    database.addChartFileName("pv_2739_normal.dsc");
    database.addChartFileName("pv_2739_extreme_1.dsc");

    const std::vector<std::string> &easy = database.charts(0);
    const std::vector<std::string> &normal = database.charts(1);
    const std::vector<std::string> &extraExtreme = database.charts(4);

    CHECK_EQ(easy.size(), 1u);
    CHECK_EQ(normal.size(), 1u);
    CHECK_EQ(extraExtreme.size(), 1u);

    if (easy.size() == 1)
        CHECK_EQ(easy[0], std::string("1000"));
    if (normal.size() == 1)
        CHECK_EQ(normal[0], std::string("2739"));
    if (extraExtreme.size() == 1)
        CHECK_EQ(extraExtreme[0], std::string("2739"));
}

TEST(chart_files_with_fewer_than_three_digits_are_ignored)
{
    // The names are zero-padded, so pv_3 is not a chart name
    SongDatabase database;
    database.addChartFileName("pv_3_easy.dsc");

    CHECK_EQ(database.charts(0).size(), 0u);
}

TEST(songs_without_database_entries_keep_a_fallback_name)
{
    SongDatabase database;
    database.addChartFileName("pv_2739_easy.dsc");

    CHECK_EQ(database.song(2739).name, std::string("pv_2739"));
}

TEST(database_text_for_ids_above_999_is_parsed)
{
    SongDatabase database;
    database.parseDatabaseText(
        "pv_273.song_name_en=Three digits\n"
        "pv_2739.song_name_en=Four digits\n"
        "pv_2739.difficulty.hard.0.level=PV_LV_09_5\n");
    database.parseScoresText(
        "pv_273.easy.0.score=111\n"
        "pv_2739.easy.0.score=222\n");

    // The four-digit entry is separate from the three-digit one
    CHECK_EQ(database.song(273).name, std::string("Three digits"));
    CHECK_EQ(database.song(273).scores[0], 111u);
    CHECK_EQ(database.song(2739).name, std::string("Four digits"));
    CHECK_EQ(database.song(2739).scores[0], 222u);
    CHECK_EQ(database.song(2739).difficulties[2], 19u);
}

TEST(scores_for_ids_above_999_round_trip)
{
    SongDatabase database;
    database.song(2739).scores[2] = 123456;
    database.song(2739).clears[2] = 87.5f;
    database.song(2739).ranks[2] = 3;

    std::string text = database.serializeScores();

    CHECK(text.find("pv_2739.hard.0.score=123456\n") != std::string::npos);
    CHECK(text.find("pv_2739.hard.0.clear=87.50\n") != std::string::npos);
    CHECK(text.find("pv_2739.hard.0.rank=3\n") != std::string::npos);

    SongDatabase other;
    other.parseScoresText(text);

    CHECK_EQ(other.song(2739).scores[2], 123456u);
    CHECK_NEAR(other.song(2739).clears[2], 87.5, 0.001);
    CHECK_EQ(other.song(2739).ranks[2], 3u);
}

TEST(chart_sorting_handles_longer_ids)
{
    SongDatabase database;
    database.addChartFileName("pv_999_easy.dsc");
    database.addChartFileName("pv_2739_easy.dsc");
    database.addChartFileName("pv_1000_easy.dsc");

    // Sort by difficulty, not by ID
    database.song(999).difficulties[0] = 30;  // 15.0
    database.song(2739).difficulties[0] = 10; // 5.0
    database.song(1000).difficulties[0] = 20; // 10.0

    database.sortCharts(false);

    const std::vector<std::string> &charts = database.charts(0);
    CHECK_EQ(charts.size(), 3u);

    if (charts.size() == 3)
    {
        CHECK_EQ(charts[0], std::string("2739"));
        CHECK_EQ(charts[1], std::string("1000"));
        CHECK_EQ(charts[2], std::string("999"));
    }
}
