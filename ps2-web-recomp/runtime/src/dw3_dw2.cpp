// DW3 XL: battlefields of Dynasty Warriors 2, as an entry of their own in Free mode's XTREME stage list.
//
// The two games share their engine, and every file of a DW2 stage has a counterpart here. dw3xl/dw2
// turns them into this game's form and puts them in one file (games/dw3xl/dw2stages.bin), made from the
// player's own DW2 disc:
//   "DW2S", the number of stages, then for each stage kParts pairs of {offset, bytes}.
//
// THE LIST. When the stage list has been made (kListMade) it gets eight more rows at its end. Each shows the
// DW3 battle of the same name (kHost): its name, picture and place on the map of China are the right ones, and so
// are the sky and the light, which stay that stage's.
//
// THE STAGE. The game finds its files through a table of {sector, sectors, bytes, 0} (kFiles) and lists of file
// numbers, a word for each of 23 maps (kLists). For a DW2 battle the rows of the host's files point past the end
// of the discs, where disc.cpp reads from our file; afterwards they are as they were.
//
// THE ARMIES are 255 records a side, DW2's own places, orders and officers; what happens to them in the battle is in dw3_dw2_script.cpp. The host's story, its scenes and its
// way of winning are left out: beat the commander, as in Versus.
//
// GATES. A gate is two leaves, a solid between them and a square in the armies' ways; the game has all of it, down to
// the leaves' turning, and starts it by a bit in kDone. DW2 opens a gate when its captain falls, and so do we.
// Two of He Fei's are drawbridges, which this game has none of: we lower them. (gate_step)
//
// DW2'S PEOPLE. One army can wear DW2's own bodies (dw3xl/dw2/bodies.py): PS2_DW2_UNITS=enemy (as it is), mine, both or
// none. A person's looks are a row of kPeople (body, colour, movements), a body's a row of kBodies with the numbers of
// its files. So for that army each DW2 body gets a row of kBodies nobody else in the battle uses, whose files are ours,
// and its people's rows name it; somebody who is on both sides gets a row of his own. (dress)
//
// HOW THEY FIGHT. DW2's people have its weapons and moves (dw3xl/dw2/arms.py). A person's row names a fighting style and a
// row of weapons; that names a model. DW2's weapons take rows of weapons and models (of the 41 special ones) nobody in the
// battle has, and four of its troops' styles, whose motions are others than DW3's, take the styles of absent officers, so the
// other army keeps DW3's. An officer's own moves are three files of his body's row: those get DW2's. DW2 knows four blows
// and four charges; the word at +0x22C of a person says after which he may stop or charge, the one at +0x270 whether the
// fourth blow is the last (99) or goes on (9A). The weapons' picture (256 x 256) lies in the
// graphics memory at 0x2F00, which no battle uses; a cave at 0x0606BE00 loads it. (arm, weapon, style)
//
// PORTRAITS go by the number of the body (kFaces, 57 of them). Whoever wears a DW2 body has one drawn from it, in his army's
// colours (dw3xl/dw2/faces.py): it is put in the place of his row's when the game is about to draw that. Rows 57 and 58
// have no portrait; they get the place of an officer who is not there. (portrait)
//
// PS2_DW2_OPEN=1 opens every gate ten seconds into the battle; PS2_DW2_WEAK=1: their captains
// and the enemy's commander fall at the first blow; PS2_DW2_LOG=3 tells each move of the player, PS2_DW2_MUSOU=1 keeps his gauge full; for tests also PS2_DW2_AT=x,y,z,to x,to z,frame:
// puts the player there, facing that way.
// PS2_DW2_PACK=<file>; PS2_DW2_LOG=1 says where the files are in memory.
#include "ps2/disc.hpp"
#include "ps2/generated.hpp"
#include "ps2/memory.hpp"
#include "ps2/system.hpp"

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace ps2::dw2 {

void script_begin(int stage, int side);   // dw3_dw2_script.cpp: what DW2's program for each stage does
void script_step();

namespace {

// patch_elf.py EMPIRES_CODE / EMPIRES_CAVES (the last five are shared with dw3_empires_battle.cpp)
constexpr std::uint32_t kListMade = 0x0606BDC0u;    // the stage list's rows are made, nothing is shown yet
constexpr std::uint32_t kStageCue = 0x0606BC84u, kOfficerCue = 0x0606BCD4u, kArmyCue = 0x0606BCA0u, kStoryCue = 0x0606BCB4u, kVerdictCue = 0x00220C80u;
constexpr std::uint32_t kMenuAnswer = 0x001D7DD0u;   // the main menu has been answered: other modes must find the game's own tables

constexpr std::uint32_t kGp = 0x002D8170u, kBattle = 0x0033490Cu, kPlain = 0x3Au;
constexpr std::uint32_t kMusic = 0x00250A40u, kLimits = 0x002539B0u, kHundredMinutes = 100u * 60u * 60u;
constexpr std::uint32_t kRows = kGp - 0x7248u, kRow = kGp - 0x72B4u;   // how many rows, and the one the list stands on
constexpr std::uint32_t kRowStage = 0x060F0D00u, kRowSides = 0x060F0C00u, kRowSide = 0x060F0800u;   // of each row: its stage, how many sides, which (four words)
constexpr std::uint32_t kListKind = 0x002D0388u, kXtremeList = 0x11u, kNoStage = 23u, kMostRows = 64u;
// The words for a row's sides ("Allied Forces"): the list looks up a byte at kSideNames + 4 * stage + side. Ours are at
// kOurNames, and the row's sides are how far those are from there.
constexpr std::uint32_t kSideNames = 0x0028B850u, kOurNames = 0x060F0E00u, kForceCue = 0x0015A90Cu, kFaceCue = 0x001C38CCu, kPanelCue = 0x001D0F00u, kWeaponCue = 0x001BEFF0u, kOfficerWeaponCue = 0x001BD600u, kStrengthCue = 0x001BEA1Cu, kStrongCue = 0x001BEA28u, kPictureCue = 0x0606BE08u, kPictureMade = 0x0606BE58u, kSheetCue = 0x00195814u;
constexpr std::uint32_t kFiles = 0x00290CF0u, kBigFile = 0x0024B148u, kNone = 0xC2Du;
constexpr std::uint32_t kUnits = 0x002FB4E0u, kArmyBytes = 255u * 32u, kWays = 0x00301DC0u, kOpening = kGp - 0x78B8u;

enum Part { textures, terrain, cells, materials, models, solids, objects, ground, walls_a, walls_b, tiles, ways, army_0, army_1, corner_map, map_materials, map_picture, map_mesh, map_heights, corner_map_0, sea, gates, who_0, who_1, kParts };
// The lists of file numbers of each part: where they are, and how far apart the maps' words.
struct List { Part part; std::uint32_t at, step; };
constexpr List kLists[] = {
    {textures, 0x24AC80, 4}, {terrain, 0x24ACE0, 4}, {terrain, 0x24AD40, 4}, {cells, 0x24ADA0, 4}, {cells, 0x24AE00, 4},
    {materials, 0x24AE60, 4}, {models, 0x24AEC0, 4}, {models, 0x24AF20, 4}, {solids, 0x24F020, 4}, {solids, 0x24F080, 4},
    {objects, 0x250BE0, 4}, {objects, 0x250C40, 4}, {ground, 0x2505D0, 4}, {walls_a, 0x250630, 4}, {walls_a, 0x2506F0, 4},
    {walls_b, 0x250750, 4}, {walls_b, 0x250810, 4}, {tiles, 0x24F240, 8}, {tiles, 0x24F300, 8}, {ways, 0x24F244, 8}, {ways, 0x24F304, 8},
    // the picture in the corner, and the briefing's map in relief
    {corner_map, 0x255790, 4}, {map_materials, 0x28D4E0, 4}, {map_picture, 0x28D480, 4}, {map_mesh, 0x28D420, 4}, {map_heights, 0x28D540, 4}, {sea, 0x24AFE0, 4}};
// Waving things of the host: none (0 = no file).
constexpr std::uint32_t kLeftOut[] = {0x24AF80};
constexpr std::uint32_t kDone = kGp - 0x7948u, kObjectList = kGp - 0x7A30u, kSolidList = kGp - 0x7B50u, kSquads = 0x002F2570u;
constexpr int kStages = 8;
constexpr std::array<std::uint32_t, kStages> kHost = {0, 1, 5, 7, 8, 11, 14, 19};
constexpr const char *kName[kStages] = {"Yellow Turban Rebellion", "Hu Lao Gate", "Guan Du", "Chang Ban", "Chi Bi", "He Fei", "Yi Ling", "Wu Zhang Plains"};

// Whose DW2's side 0 and side 1 are, by the game's numbers for forces.
constexpr std::uint8_t kForces[kStages][2] = {{0, 5}, {1, 13}, {7, 14}, {11, 7}, {3, 2}, {3, 2}, {3, 4}, {4, 2}};

std::vector<std::uint8_t> g_pack;
constexpr std::uint32_t kPeople = 0x00253B80u, kPerson = 15u, kPersons = 402u, kBodies = 0x0024B170u, kBody = 0x110u, kBodiesFiles = 0xF4u, kPlayerBody = 0x00334970u;
constexpr int kOurBodies = 39, kBodyRows = 59, kEnd = 57;   // (57 ends the lists)
constexpr std::uint32_t kFaces = 0x0046FAD0u, kFacePalettes = 0x0046F900u, kFaceBytes = 0x1400u, kPaletteBytes = 0x400u;
constexpr int kPortraits = kOurBodies * 2 + 12;   // the number of that part after the stages'
struct Face { int body = -1; std::uint32_t colour = 0, slot = 0; };
std::array<Face, kBodyRows> g_face{};             // of each row of kBodies that has a DW2 body
constexpr int kWeapons = kPortraits + 1, kWeaponPicture = kWeapons + 24, kWeaponRows = kWeapons + 25, kMoves = kWeapons + 26, kStyleMoves = kMoves + 28 * 3;   // more parts after the stages' (pack.py)
constexpr std::uint32_t kStyles = 0x0028AEC0u, kStyle = 18u, kWeaponRow = 0x00283270u, kWeaponFiles = 0x00283070u, kSheets = 0x00282A30u, kSheet = 0x1Bu;
constexpr std::uint32_t kSecondBody = 0x00334A00u, kModeFlags = 0x002D0700u;   // player 2's officer, where 0x400 says that there is one
// (the second clothes for two players of Meng Huo, Zhu Rong and Zhen Ji: with one player nobody asks for them, with two only for the players' own. dw3_blue.cpp has others.)
constexpr std::pair<std::uint32_t, std::uint32_t> kPictureFiles[] = {{2165u, 35u}, {2166u, 36u}, {2167u, 30u}};
// The officers of both players, twice the same with one player.
std::array<std::uint32_t, 2> players() {
    const std::uint32_t one = std::min<std::uint32_t>(ld32(kPlayerBody), 40u);
    return {one, (ld32(kModeFlags) & 0x400u) ? std::min<std::uint32_t>(ld32(kSecondBody), 40u) : one};
}
constexpr std::array<int, 4> kOwnStyles = {17, 18, 21, 23};
struct Arms {
    std::array<int, 24> row{}, model{}, style{};   // of each of DW2's motion sets: the row of weapons, the model's number, the style; -1 = none yet
    std::vector<std::uint32_t> rows, models, styles;   // that are free
    std::vector<int> load;                         // models no officer's body asks for
    std::uint64_t records = 0;                     // which of the 41 special models are ours, by number - 0x60
    std::uint32_t picture = kPictureFiles[0].first;   // the file number their picture goes by
    std::uint64_t sheet = 0;                       // the picture's TEX0
};
Arms g_arms;
std::uint32_t g_alone = 0;                        // (tests: PS2_DW2_ALONE's record)
struct Held { std::uint32_t at = 0; std::vector<std::uint8_t> was, ours; };
std::vector<Held> g_held;                         // portraits: what was there, what we wrote
std::array<int, kOurBodies> g_row_of{};   // the row each DW2 body has in this battle, or -1
bool g_tried = false, g_on = false;
int g_first_row = -1, g_stage = 1, g_side = 0, g_frame = 0;
constexpr int kTurning = 180;         // frames a drawbridge takes, and 80 degrees
std::array<int, 32> g_opened{};       // of each gate: the frames since it began to open, 0 = shut
std::vector<std::pair<std::uint32_t, std::uint32_t>> g_was, g_dressed;   // words of the game's tables, as they were; bytes, for the armies' looks

}  // namespace
const std::uint8_t *extra(int number, std::uint32_t &offset, std::uint32_t &bytes);
namespace {
std::uint32_t word(std::size_t at) {
    std::uint32_t v = 0;
    if (at + 4 <= g_pack.size()) std::memcpy(&v, &g_pack[at], 4);
    return v;
}
std::pair<std::uint32_t, std::uint32_t> part(int stage, int p) {
    const std::size_t at = 8 + (static_cast<std::size_t>(stage) * kParts + static_cast<std::size_t>(p)) * 8;
    return {word(at), word(at + 4)};
}

bool load() {
    if (g_tried) return !g_pack.empty();
    g_tried = true;
    const char *path = std::getenv("PS2_DW2_PACK");
    if (!path) return false;
    if (std::FILE *f = std::fopen(path, "rb")) {
        std::uint8_t part_of[65536];
        for (std::size_t n; (n = std::fread(part_of, 1, sizeof part_of, f)) > 0;) g_pack.insert(g_pack.end(), part_of, part_of + n);
        std::fclose(f);
    }
    if (g_pack.size() < 8 + kStages * kParts * 8 || std::memcmp(g_pack.data(), "DW2S", 4) != 0 || word(4) != kStages) g_pack.clear();
    std::fprintf(stderr, "[dw2] %s: %s\n", path, g_pack.empty() ? "not usable" : "eight stages");
    return !g_pack.empty();
}

void put(std::uint32_t at, std::uint32_t value) {
    g_was.emplace_back(at, ld32(at));
    st32(at, value);
}
void undress() {
    for (std::size_t i = g_dressed.size(); i-- > 0;) st8(g_dressed[i].first, static_cast<std::uint8_t>(g_dressed[i].second));
    g_dressed.clear();
    for (std::size_t i = g_held.size(); i-- > 0;) {   // only where ours still is: the game loads its pictures as it likes
        const Held &h = g_held[i];
        bool ours = true;
        for (std::uint32_t n = 0; n < h.ours.size() && ours; ++n) ours = ld8(h.at + n) == h.ours[n];
        for (std::uint32_t n = 0; n < h.was.size() && ours; ++n) st8(h.at + n, h.was[n]);
    }
    g_held.clear();
    g_face.fill({});
}
void hold(std::uint32_t at, const std::uint8_t *from, std::uint32_t bytes) {
    std::vector<std::uint8_t> ours(from, from + bytes);
    auto it = std::find_if(g_held.begin(), g_held.end(), [&](const Held &h) { return h.at == at; });
    bool same = it != g_held.end();
    for (std::uint32_t n = 0; n < bytes && same; ++n) same = ld8(at + n) == it->ours[n];
    if (!same) {   // the first time, or the game has loaded its own again
        if (it == g_held.end()) it = g_held.insert(it, Held{at, {}, {}});
        it->was.resize(bytes);
        for (std::uint32_t n = 0; n < bytes; ++n) it->was[n] = static_cast<std::uint8_t>(ld8(at + n));
    } else if (it->ours == ours) return;
    for (std::uint32_t n = 0; n < bytes; ++n) st8(at + n, ours[n]);
    it->ours = std::move(ours);
}
// The portrait the game is about to draw: -> its place, with the right picture in it.
std::uint32_t portrait(std::uint32_t row) {
    if (!g_on || row >= g_face.size() || g_face[row].body < 0) return row;
    const Face &f = g_face[row];
    const std::size_t at = 8 + static_cast<std::size_t>(kStages) * kParts * 8 + static_cast<std::size_t>(kPortraits) * 8;
    const std::uint32_t offset = word(at), counts = word(offset + 4 * static_cast<std::uint32_t>(f.body)), sets = counts >> 16;
    if (!offset || !sets) return f.slot;
    const std::size_t from = offset + 0x100 + static_cast<std::size_t>((counts & 0xFFFF) + std::min(f.colour, sets - 1)) * (kFaceBytes + kPaletteBytes);
    const std::uint32_t picture = ld32(kFaces + 4 * f.slot), colours = ld32(kFacePalettes + 8 * f.slot), grey = ld32(kFacePalettes + 8 * f.slot + 4);
    if (from + kFaceBytes + kPaletteBytes > g_pack.size() || !picture || !colours || !grey) return f.slot;
    const std::uint8_t *p = &g_pack[from], *c = p + kFaceBytes;
    std::array<std::uint8_t, kPaletteBytes> g{};
    for (std::size_t i = 0; i < kPaletteBytes; i += 4) g[i] = g[i + 1] = g[i + 2] = static_cast<std::uint8_t>((c[i] + c[i + 1] + c[i + 2]) / 3), g[i + 3] = c[i + 3];
    hold(picture + 0x80, p, kFaceBytes);
    hold(colours + 0x80, c, kPaletteBytes);
    hold(grey + 0x80, g.data(), kPaletteBytes);
    return f.slot;
}
std::vector<std::uint8_t> tables() {   // (tests: every table we lend from)
    std::vector<std::uint8_t> all;
    for (const auto &[at, bytes] : {std::pair{kPeople, kPerson * kPersons}, std::pair{kBodies, kBody * kBodyRows}, std::pair{kFiles, 16u * 3117u}, std::pair{kWeaponRow, 0x2500u}, std::pair{kStyles, kStyle * 40u}, std::pair{kSheets, 0x100u}})
        for (std::uint32_t i = 0; i < bytes; ++i) all.push_back(static_cast<std::uint8_t>(ld8(at + i)));
    return all;
}
std::vector<std::uint8_t> g_tables;   // as they were before the first battle
void leave() {
    undress();
    if (!g_tables.empty()) {
        const auto now = tables();
        std::size_t lost = 0;
        for (std::size_t i = 0; i < now.size(); ++i) lost += now[i] != g_tables[i];
        std::fprintf(stderr, "[check] left the battle: %zu bytes not back\n", lost);
    }
    for (std::size_t i = g_was.size(); i-- > 0;) st32(g_was[i].first, g_was[i].second);
    g_was.clear();
    g_on = false;
}
void enter() {
    leave();
    const std::uint32_t host = kHost[static_cast<std::size_t>(g_stage)];
    for (const List &l : kLists) {
        const std::uint32_t file = ld32(l.at + l.step * host);
        if (!file || file >= kNone) continue;
        const auto [offset, bytes] = part(g_stage, l.part == corner_map && !g_side ? corner_map_0 : l.part);   // (Yi Ling has one for each side)
        if (!bytes) {
            put(l.at + l.step * host, 0);
            continue;
        }
        const std::uint32_t row = kFiles + 16 * file;
        put(row, disc::kExtraBase + offset / disc::kSector - ld32(kBigFile));
        put(row + 4, (bytes + disc::kSector - 1) / disc::kSector);
        put(row + 8, bytes);
    }
    for (const std::uint32_t list : kLeftOut) put(list + 4 * host, 0);
    g_on = true;
    std::fprintf(stderr, "[dw2] %s, side %d\n", kName[g_stage], g_side);
}

void put8(std::uint32_t at, std::uint32_t value) {
    g_dressed.emplace_back(at, ld8(at));
    st8(at, static_cast<std::uint8_t>(value));
}
template <typename T> void put_bytes(std::uint32_t at, T value) {
    std::uint8_t b[sizeof(T)];
    std::memcpy(b, &value, sizeof b);
    for (std::uint32_t i = 0; i < sizeof b; ++i) put8(at + i, b[i]);
}
void redirect(std::uint32_t file, int number) {   // a file's row of the table -> a part of ours
    std::uint32_t offset = 0, bytes = 0;
    if (!extra(number, offset, bytes)) return;
    const std::uint32_t row = kFiles + 16 * file;
    put_bytes<std::uint32_t>(row, disc::kExtraBase + offset / disc::kSector - ld32(kBigFile));
    put_bytes<std::uint32_t>(row + 4, (bytes + disc::kSector - 1) / disc::kSector);
    put_bytes<std::uint32_t>(row + 8, bytes);
}
bool armed() {
    static const bool on = [] { const char *e = std::getenv("PS2_DW2_ARMS"); return !e || e[0] != '0'; }();
    std::uint32_t offset = 0, bytes = 0;
    return on && extra(kStyleMoves + 11, offset, bytes);
}
// What nobody in this battle has: rows of weapons, special models, styles.
void arm() {
    g_arms = {};
    g_arms.row.fill(-1), g_arms.model.fill(-1), g_arms.style.fill(-1);
    const auto both = players();
    const auto own = [&](std::uint32_t row) {   // (a player's first two weapons; the third and the special one go by his number)
        return std::any_of(both.begin(), both.end(), [&](std::uint32_t p) { const std::uint32_t first = ld16(kBodies + kBody * p + 0x10Cu); return row == first || row == first + 1; });
    };
    std::array<bool, 64> used{};
    for (std::uint32_t i = 0; i < 9; ++i) used[ld8(0x0024F9D0u + i) & 63] = true;   // always loaded
    for (const std::uint32_t p : both) used[ld8(kPeople + kPerson * p + 4) & 63] = true;
    for (std::uint32_t i = 0; i < 2 * 255; ++i)
        if (const std::uint32_t r = kUnits + 32 * i; ld8(r + 0x10))
            for (const std::uint32_t at : {10u, 12u})
                if (const std::uint32_t p = ld16(r + at); p < kPersons) used[ld8(kPeople + kPerson * p + 4) & 63] = true;
    for (std::uint32_t i = 10; i < 48; ++i) if (!own(i)) g_arms.rows.push_back(i);
    for (std::uint32_t i = 0; i < 32; ++i) if (i != both[0] && i != both[1]) g_arms.models.push_back(0x60 + i);
    for (std::uint32_t i = 26; i < 38; ++i) if (!used[i]) g_arms.styles.push_back(i);
    put_bytes<std::uint64_t>(kSheets + 8 * kSheet, 0x2F00u | 0x13ull << 16 | 256ull << 32 | 256ull << 48);
    for (const auto &[file, body] : kPictureFiles)
        if (body != both[0] && body != both[1]) { g_arms.picture = file; break; }
    redirect(g_arms.picture, kWeaponPicture);
}
int weapon(std::uint32_t set) {   // -> the row of weapons of one of DW2's motion sets
    if (set >= 24) return -1;
    if (g_arms.row[set] >= 0) return g_arms.row[set];
    std::uint32_t offset = 0, bytes = 0;
    const std::uint8_t *p = extra(kWeaponRows, offset, bytes);
    if (!p || g_arms.rows.empty() || g_arms.models.empty()) return -1;
    const std::uint32_t row = g_arms.rows.front(), model = g_arms.models.front();
    g_arms.rows.erase(g_arms.rows.begin()), g_arms.models.erase(g_arms.models.begin());
    for (std::uint32_t i = 0; i < 0x40; ++i) put8(kWeaponRow + 0x40 * row + i, p[0x40 * set + i]);
    put_bytes<std::uint16_t>(kWeaponRow + 0x40 * row + 0x38, static_cast<std::uint16_t>(model));
    redirect(ld32(kWeaponFiles + 4 * (model - 9)), kWeapons + static_cast<int>(set));
    g_arms.records |= 1ull << (model - 0x60);
    g_arms.load.push_back(static_cast<int>(model));
    g_arms.model[set] = static_cast<int>(model);
    return g_arms.row[set] = static_cast<int>(row);
}
std::uint32_t style(std::uint32_t set) {   // the troops' (14-23)
    const auto own = std::find(kOwnStyles.begin(), kOwnStyles.end(), static_cast<int>(set));
    if (own == kOwnStyles.end()) return set;
    if (g_arms.style[set] >= 0) return static_cast<std::uint32_t>(g_arms.style[set]);
    if (g_arms.styles.empty()) {
        std::fprintf(stderr, "[dw2] no room for DW2's moves %u\n", set);
        return set;
    }
    const std::uint32_t to = g_arms.styles.front(), row = kStyles + kStyle * to, from = kStyles + kStyle * set;
    g_arms.styles.erase(g_arms.styles.begin());
    for (std::uint32_t i = 0; i < kStyle; ++i)
        if (i < 6 || i >= 12) put8(row + i, ld8(from + i));   // (6 to 11 are its own three files, which become ours)
    for (std::uint32_t i = 0; i < 3; ++i) redirect(ld16(row + 6 + 2 * i), kStyleMoves + 3 * static_cast<int>(own - kOwnStyles.begin()) + static_cast<int>(i));
    g_arms.style[set] = static_cast<int>(to);
    return to;
}
bool ours(std::uint32_t row) { return g_on && std::find(g_arms.row.begin(), g_arms.row.end(), static_cast<int>(row)) != g_arms.row.end(); }
// Bits 0-5 of the word at +0x22C: after which blow he may stop; 6-11: which charges he has. DW2 has four of each.
void four_blows(std::uint32_t who) { st16(who + 0x22C, static_cast<std::uint16_t>(ld16(who + 0x22C) & 0xF3CFu)); }
void load_weapons() {   // the game loads the model each body in the battle asks for, and those of the common troops anyhow: so the common troops' bodies ask for ours
    std::array<bool, kBodyRows> here{};
    for (std::uint32_t i = 0; i < 8; ++i) here[std::min<std::uint32_t>(ld8(0x002D0238u + i), kBodyRows - 1)] = true;
    for (std::uint32_t i = 0; i < 2 * 255; ++i)
        if (const std::uint32_t r = kUnits + 32 * i; ld8(r + 0x10))
            for (const std::uint32_t at : {10u, 12u})
                if (const std::uint32_t p = ld16(r + at); p < kPersons) here[std::min<std::uint32_t>(ld8(kPeople + kPerson * p + 2), kBodyRows - 1)] = true;
    std::size_t n = 0;
    for (std::uint32_t row = 41; row < static_cast<std::uint32_t>(kBodyRows) && n < g_arms.load.size(); ++row)
        if (here[row] && row != static_cast<std::uint32_t>(kEnd)) put_bytes<std::uint16_t>(kBodies + kBody * row + 0x10Au, static_cast<std::uint16_t>(g_arms.load[n++]));
    if (std::getenv("PS2_DW2_LOG")) std::fprintf(stderr, "[dw2] %zu of DW2's weapons asked for by troops, %d bodies of troops here\n", g_arms.load.size(), static_cast<int>(std::count(here.begin() + 41, here.end(), true)));
    if (n < g_arms.load.size()) std::fprintf(stderr, "[dw2] no room for %zu of DW2's weapons\n", g_arms.load.size() - n);
}
void dress(int side, bool both) {   // side: the game's number, 0 = the player's. both: the other side wears them too
    const std::size_t extra = 8 + static_cast<std::size_t>(kStages) * kParts * 8;
    const std::uint32_t looks = word(extra + kOurBodies * 2 * 8), who = part(g_stage, side == g_side ? who_0 : who_1).first;
    const std::uint32_t ours = kUnits + static_cast<std::uint32_t>(side) * kArmyBytes, others = kUnits + static_cast<std::uint32_t>(1 - side) * kArmyBytes;
    std::array<bool, kPersons> theirs{}, taken{};
    std::array<int, kBodyRows> others_officer{};   // how many of the other side's people wear an officer's body: only the officer himself = he changes sides
    std::array<bool, kBodyRows> used{};
    const auto person = [](std::uint32_t p) { return kPeople + kPerson * p; };
    const auto body_of = [&](std::uint32_t p) { return static_cast<std::size_t>(std::min<std::uint32_t>(ld8(person(p) + 2), kBodyRows - 1)); };
    for (std::uint32_t i = 0; i < 255; ++i) {
        const std::uint32_t r = others + 32 * i, q = ours + 32 * i;
        for (const std::uint32_t at : {10u, 12u}) {
            if (const std::uint32_t p = ld16(r + at); ld8(r + 0x10) && p < kPersons) {
                theirs[p] = true;
                if (!both) used[body_of(p)] = true;
                if (body_of(p) != p) others_officer[body_of(p)] = 1;
            }
            if (const std::uint32_t p = ld16(q + at); ld8(q + 0x10) && p < kPersons) taken[p] = true;
        }
    }
    used[kEnd] = true;
    for (std::uint32_t i = 0; !both && i < 8; ++i) used[std::min<std::uint32_t>(ld8(0x002D0238u + i), kBodyRows - 1)] = true;   // always loaded
    used[std::min<std::uint32_t>(ld32(kPlayerBody), kBodyRows - 1)] = true;   // (an officer's body has his number)
    theirs[std::min<std::uint32_t>(ld32(kPlayerBody), kPersons - 1)] = true;
    auto &row_of = g_row_of;
    for (const int row : row_of)
        if (row >= 0) used[static_cast<std::size_t>(row)] = true;
    // An officer who is on both sides (Lu Bu and Zhang Liao at Hu Lao Gate, who change sides) wears the same on either.
    const auto players_own = players();
    for (std::uint32_t body = 0; body < 28; ++body)
        if (theirs[body] && !others_officer[body] && body_of(body) == body && body != players_own[0] && body != players_own[1] && taken[body]) used[body] = theirs[body] = false;
    const auto body_row = [&](std::uint32_t body) {   // -1: no row is left
        if (row_of[body] >= 0) return row_of[body];
        const int twin = static_cast<int>(body < 28 ? body : 41 + body - 28);   // DW3's body of the same person or troop
        int row = used[static_cast<std::size_t>(twin)] ? -1 : twin;
        // Other rows: only the troops', 52 to 56 and 58, then the rest from 41. A body below 41 moves by a list of its own
        // (files 6 and 7 of its row): there only the officer himself fits.
        for (int k = 0; row < 0 && k < 18; ++k)
            if (const int c = k < 7 ? 52 + k : 41 + (k - 7); !used[static_cast<std::size_t>(c)]) row = c;
        if (row < 0) {
            std::fprintf(stderr, "[dw2] side %d: no room for DW2 body %u\n", side, body);
            return -1;
        }
        used[static_cast<std::size_t>(row)] = true;
        const std::uint32_t to = kBodies + kBody * static_cast<std::uint32_t>(row), from = kBodies + kBody * static_cast<std::uint32_t>(twin);
        const std::uint32_t model = ld16(to + kBodiesFiles), picture = ld16(to + kBodiesFiles + 4);
        if (row != twin)
            for (std::uint32_t i = 0; i < kBody; ++i) put8(to + i, ld8(from + i));   // (the last file is its weapon)
        for (std::uint32_t i = 0; i < 11; ++i) put_bytes<std::uint16_t>(to + kBodiesFiles + 2 * i, static_cast<std::uint16_t>(i < 2 ? model : i < 6 ? picture : row < 41 ? ld16(from + kBodiesFiles + 2 * i) : kNone));
        for (std::uint32_t i = 0; i < 2; ++i) {
            const std::uint32_t file = kFiles + 16 * (i ? picture : model), offset = word(extra + (2 * body + i) * 8), bytes = word(extra + (2 * body + i) * 8 + 4);
            put_bytes<std::uint32_t>(file, disc::kExtraBase + offset / disc::kSector - ld32(kBigFile));
            put_bytes<std::uint32_t>(file + 4, (bytes + disc::kSector - 1) / disc::kSector);
            put_bytes<std::uint32_t>(file + 8, bytes);
        }
        if (armed() && body < 28 && row == twin) {   // his own moves: list, attacks, motions
            const std::uint32_t files = to + kBodiesFiles;
            if (body == 23 || body == 27) {   // Sima Yi and Zhang Jiao fight with a sword in DW2: the rest is Yuan Shao's, whose list is their base
                put_bytes<std::uint16_t>(files + 18, static_cast<std::uint16_t>(ld16(kBodies + kBody * 18 + kBodiesFiles + 18)));
                put8(person(body) + 4, 18);
            }
            for (std::uint32_t i = 0; i < 3; ++i) redirect(ld16(files + 12 + 2 * i), kMoves + 3 * static_cast<int>(body) + static_cast<int>(i));
        }
        if (std::getenv("PS2_DW2_LOG")) std::fprintf(stderr, "[dw2] side %d wears DW2 body %u as %d\n", side, body, row);
        return row_of[body] = row;
    };
    std::array<int, 256> person_of;    // of each DW2 unit
    std::array<bool, kPersons> done{};   // rows that have a unit's looks already
    person_of.fill(-1);
    // First the officers whose own rows are free, then the troops (there is always room for all of theirs), then the officers
    // who need another row. Who finds none stays as DW3XL has him, colours and all.
    for (std::uint32_t i = 0; i < 3 * 255; ++i) {
        const std::uint32_t squad = i % 255, round = i / 255, r = ours + 32 * squad;
        if (!ld8(r + 0x10)) continue;
        for (std::uint32_t k = 0; k < 2; ++k) {
            const std::uint32_t unit = g_pack[who + 2 * squad + k];
            const std::uint8_t *look = &g_pack[looks + 4 * unit];   // body, colour, movements
            if (unit > 253 || look[0] >= kOurBodies || (look[0] < 28) != (round != 1)) continue;
            if (round == 0 && row_of[look[0]] < 0 && used[look[0]]) continue;
            if (person_of[unit] < 0) {
                std::uint32_t p = ld16(r + 10 + 2 * k);
                if (p >= kPersons) continue;
                const int row = body_row(look[0]);
                if (row < 0) continue;
                if (theirs[p] || done[p]) {   // a row nobody here uses
                    std::uint32_t free = kPersons - 1;
                    while (free > 250 && (theirs[free] || taken[free])) --free;
                    for (std::uint32_t b = 0; b < kPerson; ++b) put8(person(free) + b, ld8(person(p) + b));
                    taken[p = free] = true;
                }
                done[p] = true;
                put8(person(p) + 2, static_cast<std::uint32_t>(row));
                put8(person(p) + 3, look[1]);
                if (look[0] >= 28 && look[2] >= 14 && look[2] < 24) put8(person(p) + 4, armed() ? style(look[2]) : look[2]);
                if (armed()) {
                    if ((look[0] == 23 || look[0] == 27) && row == static_cast<int>(look[0])) put8(person(p) + 4, 18);
                    if (const int w = weapon(look[2]); w >= 0) {
                        put8(person(p) + 13, static_cast<std::uint32_t>(w));
                        if (row < 41) {   // his own body asks for it
                            put_bytes<std::uint16_t>(kBodies + kBody * static_cast<std::uint32_t>(row) + 0x10Au, static_cast<std::uint16_t>(g_arms.model[look[2]]));
                            std::erase(g_arms.load, g_arms.model[look[2]]);
                        }
                    }
                }
                person_of[unit] = static_cast<int>(p);
                if (Face &f = g_face[static_cast<std::size_t>(row)]; f.body < 0) {
                    f = {look[0], look[1], static_cast<std::uint32_t>(row)};
                    for (std::uint32_t k = 0; row >= 57 && k < 41; ++k)   // (the table of portraits ends at 56)
                        if (!used[k] && !theirs[k] && !taken[k] && std::none_of(g_face.begin(), g_face.end(), [&](const Face &o) { return o.body >= 0 && o.slot == k; })) {
                            f.slot = k;
                            break;
                        }
                }
            }
            st16(r + 10 + 2 * k, static_cast<std::uint16_t>(person_of[unit]));
        }
    }
}

void set_armies() {
    undress();
    for (int side = 0; side < 2; ++side) {
        const auto [offset, bytes] = part(g_stage, side == g_side ? army_0 : army_1);
        for (std::uint32_t i = 0; i < kArmyBytes; ++i)
            st8(kUnits + static_cast<std::uint32_t>(side) * kArmyBytes + i, i < bytes ? g_pack[offset + i] : 0);
    }
    if (std::getenv("PS2_DW2_WEAK")) {   // (tests: gate captains who fall at the first blow)
        const auto [offset, bytes] = part(g_stage, gates);
        for (std::uint32_t i = 0; i < bytes / 8; ++i)
            st16(kUnits + kArmyBytes + 8, 1),   // and the enemy's commander
            st16(kUnits + ((g_pack[offset + 8 * i] ^ static_cast<std::uint32_t>(g_side)) * 255 + g_pack[offset + 8 * i + 1]) * 32 + 8, 1);
    }
    static const char *const wish = std::getenv("PS2_DW2_UNITS");
    const std::string_view units = wish ? wish : "enemy";
    const auto clothe = [&] {
        g_row_of.fill(-1);
        g_arms = {};
        if (armed() && units != "none") arm();
        if (units == "enemy" || units == "both") dress(1, units == "both");
        if (units == "mine" || units == "both") dress(0, units == "both");
        if (armed() && units != "none") load_weapons();
    };
    if (std::getenv("PS2_DW2_CHECK")) {   // (tests: does everything go back?)
        std::vector<std::uint8_t> units_were(2 * kArmyBytes);
        for (std::uint32_t i = 0; i < units_were.size(); ++i) units_were[i] = static_cast<std::uint8_t>(ld8(kUnits + i));
        const auto before = tables();
        if (g_tables.empty()) g_tables = before;
        clothe();
        const auto during = tables();
        undress();
        const auto after = tables();
        std::size_t lent = 0, lost = 0;
        for (std::size_t i = 0; i < before.size(); ++i) lent += before[i] != during[i], lost += before[i] != after[i];
        std::fprintf(stderr, "[check] %zu bytes lent, %zu not back\n", lent, lost);
        for (std::uint32_t i = 0; i < units_were.size(); ++i) st8(kUnits + i, units_were[i]);
    }
    clothe();
    if (static const char *alone = std::getenv("PS2_DW2_ALONE"); alone) {   // (tests: x,z: of the enemies only who begins there, and he alone; of ours only the player)
        int x = 0, z = 0;
        std::sscanf(alone, "%d,%d", &x, &z);
        for (std::uint32_t i = 0; i < 2 * 255; ++i) {
            const std::uint32_t r = kUnits + 32 * i;
            const bool he = i >= 255 && std::abs(static_cast<int>(ld16(r)) * 100 - x) < 100 && std::abs(static_cast<int>(ld16(r + 2)) * 100 - z) < 100;
            if (i == 254 || (!he && i % 255 == 0)) continue;   // (without the commanders the battle is over)
            if (!he) st8(r + 0x10, 0), st16(r + 8, 0);
            else st8(r + 0x10, 1), st8(r + 0x13, 1), st8(r + 0x14, 7), st8(r + 0x15, 0), st8(r + 0x11, static_cast<std::uint8_t>(i % 255)), st16(r + 0x1E, 0x226), g_alone = i, std::fprintf(stderr, "[dw2] alone: record %u person %u\n", i, ld16(r + 10));
        }
    }
    // The player's side is side 0: on DW2's other side the squares' owners change places.
    if (g_side)
        for (std::uint32_t i = 0; i < 33 * 33; ++i) {
            const std::uint32_t v = ld8(kWays + i);
            if (v & 0x30) st8(kWays + i, static_cast<std::uint8_t>((v & ~0x30u) | (v & 0x10) << 1 | (v & 0x20) >> 1));
        }
    st32(kOpening, 0);
    g_opened.fill(0);
    g_frame = 0;
    script_begin(g_stage, g_side);
    // Some of the hosts' battles have rules of their own by their number (Lu Bu's at Chi Bi puts people elsewhere).
    // A plain one takes its place, with the host's music and DW2's limit.
    put(kMusic + 4 * kPlain, ld32(kMusic + 4 * ld8(kBattle)));
    put(kLimits + 4 * kPlain, kHundredMinutes);
    st8(kBattle, kPlain);
}

// The solids of a flag: those that are there until it is set go, those that wait for it come.
void solids_of(std::uint32_t flag) {
    for (std::uint32_t s = ld32(kSolidList); s; s = ld32(s + 0x44))
        if (!ld8(s + 0x5B) && ld8(s + 0x5D) == flag && ld8(s + 0x5F) >= 3) st16(s + 0x56, static_cast<std::uint16_t>((ld16(s + 0x56) & ~1u) | (ld8(s + 0x5F) == 3)));
}
// A drawbridge lies down in the file. angle = how far it is up; the turn goes before its own direction.
void tilt(std::uint32_t flag, double angle) {
    static std::array<float, 8> down[2];
    for (std::uint32_t o = ld32(kObjectList); o; o = ld32(o + 0x84)) {
        if (ld8(o + 0x94) || ld8(o + 0x96) != flag) continue;
        auto &rows = down[flag & 1];
        if (g_frame == 1)
            for (std::uint32_t i = 0; i < 8; ++i) rows[i] = std::bit_cast<float>(ld32(o + 0x10 + 4 * i));
        const float c = static_cast<float>(std::cos(angle)), s = static_cast<float>(std::sin(angle));
        for (std::uint32_t i = 0; i < 4; ++i) {
            st32(o + 0x10 + 4 * i, std::bit_cast<std::uint32_t>(c * rows[i] + s * rows[4 + i]));
            st32(o + 0x20 + 4 * i, std::bit_cast<std::uint32_t>(c * rows[4 + i] - s * rows[i]));
        }
        st32(o + 0x90, ld32(o + 0x90) & ~0x10u);   // (the game hides what waits for a flag)
    }
}
// Once a frame of the battle.
void gate_step() {
    const auto [offset, bytes] = part(g_stage, gates);
    static const bool all = std::getenv("PS2_DW2_OPEN") != nullptr;
    if (++g_frame == 1 && g_side)   // Walls for one side's squads only: 4 for side 0's, 5 for side 1's.
        for (std::uint32_t i = 0, row = ld32(0x00317B30u); i < ld32(0x00317B34u); ++i, row += 0x20)
            if (const std::uint32_t type = ld16(row + 0x18); type == 4 || type == 5) st16(row + 0x18, static_cast<std::uint16_t>(9 - type));
    if (g_frame == 2)   // The game starts every water with the same flow (0x17B970) and never uses a stage's own.
        if (const std::uint32_t flow = ld32(kGp - 0x7BB0u); flow)
            for (const auto [from, size] = part(g_stage, sea); const std::uint32_t at : {12u, 16u, 20u, 24u, 28u, 32u, 36u, 40u})
                for (std::uint32_t row = 0; at + 0x20 + 0x44 * row + 4 <= size && row < 2; ++row)
                    for (const std::uint32_t pass : {0u, 0x20u}) st32(flow + at + pass + 0x44 * row, word(from + at + pass + 0x44 * row));
    for (std::uint32_t i = 0; i < bytes / 8 && i < g_opened.size(); ++i) {
        const std::uint8_t *g = &g_pack[offset + 8 * i];   // the captain's side and record, flag, row and column of the square, drawbridge
        const std::uint32_t who = (g[0] ^ static_cast<std::uint32_t>(g_side)) * 255 + g[1], flag = g[2];
        int &open = g_opened[i];
        if (g[5] && open <= kTurning) tilt(flag, (kTurning - open) * (80.0 / kTurning) * 3.14159265358979 / 180);
        if (!open) {
            if ((g_frame < 60 || ld16(kSquads + who * 0x48 + 0x2E)) && !(all && g_frame > 600)) continue;   // (his own health; +0x3D would wait until the last of his men has fled)
            st32(kDone, ld32(kDone) | 1u << flag);
            const std::uint32_t square = kWays + 33u * g[3] + g[4];
            st8(square, static_cast<std::uint8_t>(ld8(square) & 3));
            if (!g[5]) solids_of(flag);
            std::fprintf(stderr, "[dw2] gate %u opens at frame %d (captain %u of side %u)\n", flag, g_frame, g[1], g[0]);
        }
        if (open <= kTurning && ++open == kTurning && g[5]) solids_of(flag + 10);
    }
}

// PS2_DW2_ARMY=<file>[,seconds]: both armies as they are every so many seconds (5), of any battle: a frame number, then 510
// squads of 0x48 bytes, 510 records of 32 and the 33 x 33 squares of the ways (test/march.py reads it).
void record_armies() {
    static std::FILE *out = nullptr;
    static int every = 0, frame = 0;
    if (!every) {
        every = -1;
        if (const char *e = std::getenv("PS2_DW2_ARMY")) {
            const std::string_view all = e;
            const auto comma = all.rfind(',');
            out = std::fopen(std::string(all.substr(0, comma)).c_str(), "wb");
            every = 60 * (comma == all.npos ? 5 : std::max(std::atoi(e + comma + 1), 1));
        }
    }
    if (!out || frame++ % every) return;
    std::vector<std::uint8_t> all(4 + 510 * 0x48 + 510 * 32 + 33 * 33);
    std::memcpy(all.data(), &frame, 4);
    std::size_t at = 4;
    for (const auto &[from, size] : {std::pair{kSquads, 510u * 0x48u}, std::pair{kUnits, 510u * 32u}, std::pair{kWays, 33u * 33u}})
        for (std::uint32_t i = 0; i < size; ++i) all[at++] = ld8(from + i);
    std::fwrite(all.data(), 1, all.size(), out);
    std::fflush(out);
}

}  // namespace

// dw3_blue.cpp: a part after the stages' (the bodies' models and textures, the units' looks, Blue's).
const std::uint8_t *extra(int number, std::uint32_t &offset, std::uint32_t &bytes) {
    if (!load()) return nullptr;
    const std::size_t at = 8 + static_cast<std::size_t>(kStages) * kParts * 8 + static_cast<std::size_t>(number) * 8;
    offset = word(at), bytes = word(at + 4);
    return offset && static_cast<std::size_t>(offset) + bytes <= g_pack.size() ? &g_pack[offset] : nullptr;
}
// disc.cpp: sectors past the discs.
bool read(std::uint32_t sector, std::uint32_t count, void *out) {
    const std::size_t from = static_cast<std::size_t>(sector) * disc::kSector, want = static_cast<std::size_t>(count) * disc::kSector;
    std::memset(out, 0, want);
    if (from >= g_pack.size()) return false;
    std::memcpy(out, &g_pack[from], std::min(want, g_pack.size() - from));
    return true;
}

bool on_break(Cpu &c, std::uint32_t pc) {
    switch (pc) {
    case kMenuAnswer:
    case kStageCue:
        leave();
        g_first_row = -1;
        return false;
    case kListMade: {
        if (ld32(kListKind) != kXtremeList || !load()) return true;
        std::uint32_t rows = ld32(kRows), at = 0;
        while (at < rows && ld32(kRowStage + 4 * at) != kNoStage) ++at;   // (short lists are filled up with empty rows)
        g_first_row = static_cast<int>(at);
        for (std::uint32_t i = 0; i < kStages; ++i, ++at) {
            const std::uint32_t names = kOurNames + 2 * i;
            st32(kRowStage + 4 * at, kHost[i]);
            st32(kRowSides + 4 * at, 2);
            for (std::uint32_t side = 0; side < 2; ++side) {
                st8(names + side, kForces[i][side]);
                st32(kRowSide + 16 * at + 4 * side, names + side - kSideNames - 4 * kHost[i]);
            }
        }
        st32(kRows, at);
        return true;
    }
    case kOfficerCue: {
        const int row = static_cast<int>(ld32(kRow)) - g_first_row;
        if (g_first_row < 0 || row < 0 || row >= kStages) return false;
        // The caller keeps the answers of the list: the stage at sp + 0x38, its side at sp + 0x3C.
        const std::uint32_t answer = c.r[29].w[0] + 0x3C;
        g_stage = row, g_side = ld32(answer) + kSideNames + 4 * kHost[static_cast<std::size_t>(row)] - kOurNames - 2 * static_cast<std::uint32_t>(row) == 1;
        st32(answer, 0);
        enter();
        return false;
    }
    case kArmyCue:
        if (!g_on) return false;
        set_armies();
        return true;
    case kStoryCue:
        record_armies();
        if (!g_on) return false;
        gate_step();
        script_step();
        if (static const bool live = std::getenv("PS2_DW2_LIVE") != nullptr; live)   // (tests: the player cannot be beaten)
            if (const std::uint32_t player = ld32(0x004B03A0u + 0x24u); player > 0x00100000u && player < 0x08000000u) st16(player + 0x21C, std::max<std::uint16_t>(ld16(player + 0x21C), 200));
        if (static const char *log = std::getenv("PS2_DW2_LOG"); log && std::atoi(log) == 3) {   // each move of the player: number, frames
            static std::uint32_t before = 0xFFFFu;
            const std::uint32_t player = ld32(0x004B03A0u + 0x24u);
            if (player > 0x00100000u && player < 0x08000000u) {
                if (std::getenv("PS2_DW2_MUSOU") && (g_frame < 60 || ld16(player + 0x3C) == 0)) st16(player + 0x222, ld16(player + 0x252));   // (while he stands: it must run out in the Musou)
                {   // what the enemies near him lose
                    static std::array<int, 1019> health{};
                    int lost = 0, whom = 0;
                    for (std::uint32_t i = 0; i < 1019; ++i) {
                        const std::uint32_t who = ld32(ld32(0x00302620u) + i * 0x70 + 0xC);
                        const int now = who > 0x00100000u && who < 0x08000000u && ld8(who + 0x234) == 1 ? static_cast<std::int16_t>(ld16(who + 0x21C)) : 0;
                        if (health[i] > now && now >= 0 && who > 0x00100000u && who < 0x08000000u) lost += health[i] - now, ++whom;
                        health[i] = now;
                    }
                    if (lost) std::fprintf(stderr, "[hit] f%d in %02X %u frame %.0f: %d of %d\n", g_frame, ld16(player + 0x3C), before, std::bit_cast<float>(ld32(player)), lost, whom);
                }
                if (const std::uint32_t now = ld16(player + 0x3C); now != before) before = now, std::fprintf(stderr, "[move] f%d %02X of %u beaten %u\n", g_frame, now, ld32(ld32(player + 0x30) + 4), ld16(0x00334944u));
            }
        }
        if (static const char *tour = std::getenv("PS2_DW2_TOUR"); tour) {   // (tests: every 200 frames to where another squad began, all over the map; =n begins with the n-th)
            static float x = 0, z = 0;
            const int step = g_frame / 200, phase = g_frame % 200;
            const std::uint32_t player = ld32(0x004B03A0u + 0x24u), squad = kSquads + (ld32(0x00334974u) * 255 + ld32(0x0033496Cu)) * 0x48;
            const auto stf = [](std::uint32_t where, float v) { st32(where, std::bit_cast<std::uint32_t>(v)); };
            if (step > 0 && phase < 6 && player > 0x00100000u) {
                if (!phase) {
                    std::vector<std::uint32_t> all;
                    for (std::uint32_t i = 0; i < 510; ++i) if (ld8(kUnits + 32 * i + 0x10) && ld16(kUnits + 32 * i)) all.push_back(i);
                    if (all.empty()) return true;
                    const std::uint32_t r = kUnits + 32 * all[static_cast<std::size_t>(step - 1 + std::atoi(tour)) * 37 % all.size()];
                    x = ld16(r) * 100.0f, z = ld16(r + 2) * 100.0f + 150.0f;
                    std::fprintf(stderr, "[tour] f%d %.0f %.0f\n", g_frame, x, z);
                }
                stf(player + 0x50, x), stf(player + 0x54, -3000.0f), stf(player + 0x58, z), stf(squad + 4, x), stf(squad + 8, z);
                const float turn = static_cast<float>(step) * 1.1f;
                stf(0x00282CC0u + 0x24, turn);
                stf(0x00282CC0u + 0x30, x - std::sin(turn) * 600), stf(0x00282CC0u + 0x34, -3250.0f), stf(0x00282CC0u + 0x38, z - std::cos(turn) * 600);
            }
            if (phase == 190 && player > 0x00100000u) std::fprintf(stderr, "[tour] f%d stands at %.0f %.0f %.0f\n", g_frame, std::bit_cast<float>(ld32(player + 0x50)), std::bit_cast<float>(ld32(player + 0x54)), std::bit_cast<float>(ld32(player + 0x58)));
        }
        if (g_alone && g_frame > 830 && g_frame % 200 < 4) {   // (tests: the player stays beside him)
            const auto ldf = [](std::uint32_t where) { return std::bit_cast<float>(ld32(where)); };
            const auto stf = [](std::uint32_t where, float v) { st32(where, std::bit_cast<std::uint32_t>(v)); };
            const std::uint32_t player = ld32(0x004B03A0u + 0x24u), squad = kSquads + (ld32(0x00334974u) * 255 + ld32(0x0033496Cu)) * 0x48, his = kSquads + g_alone * 0x48;
            const float x = ldf(his + 4), z = ldf(his + 8);
            if (g_frame % 200 == 0) {
                std::fprintf(stderr, "[alone] f%d at %.0f %.0f, the player at %.0f %.0f;", g_frame, x, z, ldf(player + 0x50), ldf(player + 0x58));
                for (std::uint32_t i = 0; i < 0x48; i += 4) std::fprintf(stderr, " %08X", ld32(his + i));
                std::fprintf(stderr, " | record");
                for (std::uint32_t i = 0; i < 32; i += 4) std::fprintf(stderr, " %08X", ld32(kUnits + 32 * g_alone + i));
                std::fprintf(stderr, "\n");
            }
            if (player > 0x00100000u && std::hypot(ldf(player + 0x50) - x, ldf(player + 0x58) - z) > 700.0f) stf(player + 0x50, x), stf(player + 0x54, ldf(player + 0x54) - 300.0f), stf(player + 0x58, z + 220.0f), stf(squad + 4, x), stf(squad + 8, z + 220.0f);
        }
        if (static const char *at = std::getenv("PS2_DW2_AT"); at) {
            float x = 0, y = 0, z = 0, tx = 0, tz = 0;
            int frame = 120;
            const int n = std::sscanf(at, "%f,%f,%f,%f,%f,%d", &x, &y, &z, &tx, &tz, &frame);
            const auto stf = [](std::uint32_t where, float v) { st32(where, std::bit_cast<std::uint32_t>(v)); };
            const std::uint32_t player = ld32(0x004B03A0u + 0x24u), squad = kSquads + (ld32(0x00334974u) * 255 + ld32(0x0033496Cu)) * 0x48;
            if (n >= 3 && g_frame >= frame && g_frame < frame + 5 && player > 0x00100000u) {
                stf(player + 0x50, x), stf(player + 0x54, y), stf(player + 0x58, z), stf(squad + 4, x), stf(squad + 8, z);
                if (n >= 5) {   // the camera behind him, so that "up" goes there
                    const float dx = tx - x, dz = tz - z, l = std::hypot(dx, dz), ux = dx / l, uz = dz / l;
                    stf(0x00282CC0u + 0x24, std::atan2(ux, uz));
                    stf(0x00282CC0u + 0x30, x - ux * 600), stf(0x00282CC0u + 0x34, y - 250), stf(0x00282CC0u + 0x38, z - uz * 600);
                }
            }
        }
        if (static bool told = false; !told && std::getenv("PS2_DW2_LOG")) {
            told = true;
            std::fprintf(stderr, "[dw2] in memory: terrain %08X cells %08X models %08X materials %08X, ground %08X, objects %08X, solids %08X\n", ld32(kGp - 0x7B98), ld32(kGp - 0x7BA8), ld32(kGp - 0x7BC0),
                         ld32(kGp - 0x7BBC), ld32(kGp - 0x7AD8), ld32(0x002D0704), ld32(0x002D05EC));
        }
        if (std::getenv("PS2_DW2_LOG")) {   // (tests: the attacks of everybody in a DW2 body: how often each was begun)
            static std::array<std::uint16_t, 1019> before{};
            static std::array<std::array<int, 256>, kOurBodies> begun{};
            if (g_frame < 3) begun = {};
            const std::uint32_t pool = ld32(0x002D0640u);
            for (std::uint32_t i = 1; pool > 0x00100000u && i < 1019; ++i) {
                const std::uint32_t who = pool + 0x290 * i, row = ld8(who + 0x242), now = ld16(who + 0x3C);
                if (row < g_face.size() && g_face[row].body >= 0 && now != before[i] && now >= 0x96 && now < 256) {
                    ++begun[static_cast<std::size_t>(g_face[row].body)][now];
                    if (now == 0x9A || now == 0x9B || (now >= 0xA2 && now <= 0xA4)) std::fprintf(stderr, "[moves] f%d %02X of body %d row %u weapon %u style %u may %04X side %u kind %u after %02X\n", g_frame, now, g_face[row].body, row, ld8(who + 0x247), ld8(who + 0x244), ld16(who + 0x22C), ld8(who + 0x234), ld8(who + 0x232), before[i]);
                }
                before[i] = static_cast<std::uint16_t>(now);
            }
            if (g_frame % 600 == 599)
                for (std::size_t b = 0; b < begun.size(); ++b)
                    if (std::any_of(begun[b].begin(), begun[b].end(), [](int n) { return n > 0; })) {
                        std::fprintf(stderr, "[moves] f%d body %zu:", g_frame, b);
                        for (std::size_t m = 0; m < 256; ++m) if (begun[b][m]) std::fprintf(stderr, " %02zX x%d", m, begun[b][m]);
                        std::fprintf(stderr, "\n");
                    }
        }
        if (std::getenv("PS2_DW2_LOG") && g_frame % 300 == 299) {   // (tests: who of the soldiers and officers near does not wear what his army should)
            std::array<std::array<int, 2>, 2> worn{};   // side; DW2's, DW3XL's
            const std::uint32_t pool = ld32(0x002D0640u);
            for (std::uint32_t i = 1; pool > 0x00100000u && i < 1019; ++i) {
                const std::uint32_t who = pool + 0x290 * i, side = ld8(who + 0x234), row = ld8(who + 0x242);
                if (side > 1 || row >= g_face.size() || static_cast<std::int16_t>(ld16(who + 0x21C)) <= 0) continue;
                const bool ours = g_face[row].body >= 0;
                ++worn[side][!ours];
                if (side == 1 && row < 41 && row > 1) std::fprintf(stderr, "[officers] f%d body %d row %u name %u weapon %u health %d at %.0f %.0f\n", g_frame, g_face[row].body, row, ld8(who + 0x241), ld8(who + 0x247), static_cast<std::int16_t>(ld16(who + 0x21C)), std::bit_cast<float>(ld32(who + 0x50)), std::bit_cast<float>(ld32(who + 0x58)));
                if (ours != (side == 1)) std::fprintf(stderr, "[looks] f%d side %u body %u colour %u name %u, squad %u man %u\n", g_frame, side, row, ld8(who + 0x243), ld8(who + 0x241), ld8(who + 0x239), ld8(who + 0x23A));
            }
            std::fprintf(stderr, "[looks] f%d side 0: %d DW2, %d DW3XL; side 1: %d DW2, %d DW3XL\n", g_frame, worn[0][0], worn[0][1], worn[1][0], worn[1][1]);
        }
        if (static int n = 0; std::getenv("PS2_DW2_LOG") && ++n % (std::atoi(std::getenv("PS2_DW2_LOG")) > 1 ? 4 : n < 400 ? 25 : 200) == 1) {
            std::fprintf(stderr, "[dw2] people:");
            const std::uint32_t mine = ld32(0x0033496Cu), army = ld32(0x00334974u), record = kUnits + (army * 255 + mine) * 32, squad = 0x002F2570u + (army * 255 + mine) * 0x48;
            std::fprintf(stderr, " record %u of side %u at %u %u, squad %.0f %.0f;", mine, army, ld16(record), ld16(record + 2), std::bit_cast<float>(ld32(squad + 4)), std::bit_cast<float>(ld32(squad + 8)));
            const std::uint32_t pool = ld32(0x002D0640u), player = ld32(0x004B03A0u + 0x24u);
            for (std::uint32_t who : {player, pool + 0x290, pool + 0x290 * 9})
                if (who > 0x00100000u) std::fprintf(stderr, " (%.0f %.0f %.0f)", std::bit_cast<float>(ld32(who + 0x50)), std::bit_cast<float>(ld32(who + 0x54)), std::bit_cast<float>(ld32(who + 0x58)));
            std::fprintf(stderr, "\n");
        }
        c.r[3].d[0] = 1;
        return true;
    case kForceCue:
        if (!g_on) return false;
        c.r[2].d[0] = kForces[g_stage][(c.r[4].w[0] & 1) ^ static_cast<std::uint32_t>(g_side)];
        return true;
    case kFaceCue:
        c.r[17].d[0] = portrait(c.r[4].w[0]);
        return true;
    case kWeaponCue: {   // sb a1,0x247(a0): his weapon. DW2's people do four blows and four charges, like the game's own with a first weapon
        const std::uint32_t who = c.r[4].w[0], row = c.r[5].w[0] & 0xFFu;
        st8(who + 0x247, static_cast<std::uint8_t>(row));
        if (ours(row)) four_blows(who);
        return true;
    }
    case kOfficerWeaponCue: {   // at the highest difficulty the enemy's officers have their best weapon: DW2's have DW2's
        const std::uint32_t record = ld32(c.r[20].w[0]), p = ld16(record + 10), row = p < kPersons ? ld8(kPeople + kPerson * p + 13) : 0xFFu;
        c.r[2].d[0] = c.r[4].w[0] + 0x59u;
        if (ours(row)) c.r[2].d[0] = row, four_blows(c.r[19].w[0]);
        return true;
    }
    case kStrengthCue: {   // and the strength of the one they had
        const std::uint32_t who = c.r[19].w[0], row = ld8(who + 0x247), name = ld8(who + 0x241);
        c.r[5].d[0] = ours(row) && ld32(0x00334AFCu) == 3 && ld8(who + 0x234) == 1 && name < 41 ? name + 0x59u : row;
        return true;
    }
    case kStrongCue: {   // but not its fifth and sixth blow
        const std::uint32_t who = c.r[19].w[0];
        c.r[1].d[0] = 0x00330000u;
        if (ours(ld8(who + 0x247))) st32(who + 0x270, ld32(who + 0x270) & ~0x30000u);
        return true;
    }
    case kPictureCue:   // the weapons' pictures are being loaded: the number of a third file, or 0
        c.r[2].d[0] = g_on && g_arms.records ? g_arms.picture : 0;
        return true;
    case kPictureMade:
        g_arms.sheet = c.r[2].d[0];
        c.r[4].d[0] = ld64(c.r[29].w[0] + 0x10);
        return true;
    case kSheetCue: {   // ld v0,-0x7740(gp): the picture of special weapon s1 (from 0x57 on)
        const std::uint32_t record = c.r[17].w[0] - 0x57u;
        c.r[2].d[0] = g_on && g_arms.sheet && record < 41 && (g_arms.records >> record & 1) ? g_arms.sheet : ld64(kGp - 0x7740u);
        return true;
    }
    case kPanelCue: {
        const std::uint32_t who = c.r[16].w[0], row = ld8(who + 0x242);
        if (g_on && row < g_face.size()) g_face[row].colour = ld8(who + 0x243);
        c.r[2].d[0] = row;
        return true;
    }
    case kVerdictCue:
        if (!g_on) return false;
        c.r[4].d[0] = 9;
        return true;
    default: return false;
    }
}

}  // namespace ps2::dw2
