// DW3 XL: Blue, the blue general of Dynasty Warriors 2's opening, as an officer of Free mode.
//
// The game counts 41 officers in some seventy places, so Blue is no 42nd to it. He has a place in Free mode's officer
// list (kListed: person 41, a row the game leaves empty), with his own name, faces and numbers. When he is chosen
// (kChosen) the game is told Gan Ning, whose movements and weapon he has, and from then on Gan Ning's name, body and
// face are Blue's. If Gan Ning himself is in that battle he gets rows of his own (armies). All of it is put back before
// the next list or menu.
//
// HIS RECORD (health, Musou, attack, defence, weapons: 24 bytes at kRecords) is his own, in blue.sav beside the pack. It
// starts as Zhao Yun's is, with Gan Ning's weapons. A battle writes what was won into Gan Ning's record (kSaved): it is
// taken from there, and Gan Ning's is as it was before anything is saved.
//
// HIS MOVES are DW2's (its set SWORD2), in files of his own for the list of movements, the attacks and the motions: DW3 XL's
// are of the same kinds (dw3xl/dw2/moves.py). What DW2 has no move for stays Gan Ning's.
//
// His model, texture and pictures are made by dw3xl/dw2/blue.py and come with the pack of dw3_dw2.cpp.
#include "ps2/disc.hpp"
#include "ps2/generated.hpp"
#include "ps2/memory.hpp"
#include "ps2/system.hpp"

#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <string>
#include <utility>
#include <vector>

namespace ps2::dw2 {
const std::uint8_t *extra(int number, std::uint32_t &offset, std::uint32_t &bytes);   // dw3_dw2.cpp
}

namespace ps2::blue {

namespace {

// patch_elf.py BLUE_CODE
constexpr std::uint32_t kListed = 0x001E4A30u;   // was addiu v0,zero,1: the officer list has been made (s4 = the mode, s0 = whose)
constexpr std::uint32_t kFigure = 0x001E8038u;   // was lw a2,-0x7180(gp): the large picture of person a0
constexpr std::uint32_t kChosen = 0x00159A40u;   // was addiu sp,sp,-0x80: a0 = the first player's officer
constexpr std::uint32_t kSaved = 0x00212A74u;    // was ld ra,0x50(sp): what was won is in the officers' records
constexpr std::uint32_t kSheet = 0x0015313Cu;    // was move a2,zero: the sheet of names has been read, a0 = where
constexpr std::uint32_t kLabel = 0x0015318Cu;    // was move t5,a3: name a1 of the sheet is drawn (a0 = 0)
constexpr std::uint32_t kBanner = 0x00214E1Cu;   // was lw v1,0(s0): which banner is read, s1 = where they are
constexpr std::uint32_t kMenuAnswer = 0x001D7DD0u, kStageCue = 0x0606BC84u, kArmyCue = 0x0606BCA0u;

constexpr std::uint32_t kBlue = 41u, kHost = 25u, kLike = 0u;   // his place; Gan Ning; Zhao Yun
constexpr std::uint32_t kGp = 0x002D8170u, kLook = kGp - 0x7180u, kCount = kGp - 0x7164u, kList = 0x004B3120u;
constexpr std::uint32_t kPeople = 0x00253B80u, kPerson = 15u, kPersons = 402u, kForces = 0x00253420u, kNames = 0x00252930u, kName = 220u /* no officer's: the bodyguards' */, kNameText = 0x060F11B0u;
constexpr std::uint32_t kRecords = 0x002AFF78u, kRecord = 24u, kBodies = 0x0024B170u, kBody = 0x110u, kBodyFiles = 0xF4u;
constexpr std::uint32_t kFiles = 0x00290CF0u, kBigFile = 0x0024B148u, kUnits = 0x002FB4E0u;
constexpr std::uint32_t kFacePalettes = 0x0046F900u, kFaces = 0x0046FAD0u, kFigurePalettes = 0x004B2E30u, kFigures = 0x004B2F80u;
constexpr std::uint32_t kFaceBytes = 0x1400u, kFigureBytes = 0x1E000u, kPaletteBytes = 0x400u, kSpareFace = 56u;
// Pictures the game reads by the officer's number from one place: where that is, and sectors each.
// The second clothes of five officers, small, for two players: with one player nobody asks for them, so ours go by their
// numbers. (Not the models for two players: people far away wear those.)
constexpr std::uint16_t kSpareFiles[] = {2160, 2161, 2162, 2163, 2164};
constexpr std::uint32_t kSpareBodies[] = {33, 29, 31, 32, 34};   // whose clothes those are
constexpr std::uint16_t kOtherFile = 2168;   // Da Qiao's: in place of the one of them that player 2 wears
constexpr std::uint32_t kModeFlags = 0x002D0700u, kSecond = 0x00334A00u;   // 0x400 = two players; player 2's officer
constexpr std::uint32_t kGameOver = 0x00290D30u, kGameOverSectors = 0x8Du, kPoints = 0x00296910u, kPointsSectors = 61u;
constexpr std::uint32_t kBanners = 0x00298C30u, kBannerSectors = 9u, kBannerNumber = 40u + 25u;   // ("Gan Ning Defeated"; the others of that place stay)
constexpr std::uint32_t kCell = 288u;   // his name on the sheet: the first cell of the 19th row, below all that is used
enum Extra { model = 79, texture, face, figure, label, game_over, points, defeated, moves, attacks, motions };   // numbers of our parts after the stages' (pack.py)

// What we wrote and what was there. It goes back only where ours still is: the game frees and loads its pictures as it likes.
struct Block {
    std::uint32_t at = 0;
    std::vector<std::uint8_t> was, ours;
};
using Bytes = std::vector<Block>;
Bytes g_list, g_battle, g_drawn;   // what was there: for the list, for the battle, for the large picture
bool g_offered = false, g_is = false;
std::array<std::uint8_t, kRecord> g_own{}, g_hosts{};
std::array<std::uint8_t, kPerson> g_host_person{};
std::array<std::uint8_t, kBody> g_host_body{};
bool g_known = false;
std::uint32_t g_host_name = 0, g_host_label = 0;   // Gan Ning's name, and the number he has for it while his own is Blue's

void put(Bytes &was, std::uint32_t at, const void *from, std::size_t n) {
    const auto *b = static_cast<const std::uint8_t *>(from);
    Block k{at, std::vector<std::uint8_t>(n), std::vector<std::uint8_t>(b, b + n)};
    for (std::size_t i = 0; i < n; ++i) k.was[i] = static_cast<std::uint8_t>(ld8(at + static_cast<std::uint32_t>(i))), st8(at + static_cast<std::uint32_t>(i), b[i]);
    was.push_back(std::move(k));
}
template <typename T> void put(Bytes &was, std::uint32_t at, T v) { put(was, at, &v, sizeof v); }
void back(Bytes &was) {
    for (std::size_t i = was.size(); i-- > 0;) {
        const Block &k = was[i];
        bool ours = true;
        for (std::size_t n = 0; n < k.ours.size() && ours; ++n) ours = ld8(k.at + static_cast<std::uint32_t>(n)) == k.ours[n];
        for (std::size_t n = 0; n < k.was.size() && ours; ++n) st8(k.at + static_cast<std::uint32_t>(n), k.was[n]);
    }
    was.clear();
}
void read(std::uint32_t at, std::uint8_t *to, std::size_t n) {
    for (std::size_t i = 0; i < n; ++i) to[i] = static_cast<std::uint8_t>(ld8(at + static_cast<std::uint32_t>(i)));
}
void write(std::uint32_t at, const std::uint8_t *from, std::size_t n) {
    for (std::size_t i = 0; i < n; ++i) st8(at + static_cast<std::uint32_t>(i), from[i]);
}

std::string path() {
    if (const char *own = std::getenv("PS2_BLUE_SAVE")) return own;   // (tests)
    const char *pack = std::getenv("PS2_DW2_PACK");
    std::string p = pack ? pack : "";
    const std::size_t at = p.find_last_of("/\\");
    return (at == std::string::npos ? std::string() : p.substr(0, at + 1)) + "blue.sav";
}
void know() {   // his record
    if (g_known) return;
    g_known = true;
    if (std::FILE *f = std::fopen(path().c_str(), "rb")) {
        const bool whole = std::fread(g_own.data(), 1, kRecord, f) == kRecord;
        std::fclose(f);
        if (whole) return;
    }
    read(kRecords + kRecord * kHost, g_own.data(), kRecord);
    read(kRecords + kRecord * kLike, g_own.data(), 6);   // health, Musou, attack, defence
    std::memset(g_own.data() + 12, 0, 4);                // the most points: none yet
    std::memset(g_own.data() + 20, 0, 4);                // no story
}

// His face in the place of a body's: picture, colours, and the colours of one who cannot be chosen.
void put_face(Bytes &was, std::uint32_t body) {
    std::uint32_t offset = 0, bytes = 0;
    const std::uint8_t *p = dw2::extra(face, offset, bytes);
    const std::uint32_t picture = ld32(kFaces + 4 * body), colours = ld32(kFacePalettes + 8 * body), grey = ld32(kFacePalettes + 8 * body + 4);
    if (!p || bytes < kFaceBytes + kPaletteBytes || !picture || !colours || !grey) return;
    put(was, picture + 0x80, p, kFaceBytes);
    put(was, colours + 0x80, p + kFaceBytes, kPaletteBytes);
    std::array<std::uint8_t, kPaletteBytes> g{};
    for (std::size_t i = 0; i < kPaletteBytes; i += 4) {
        const std::uint8_t *c = p + kFaceBytes + i;
        g[i] = g[i + 1] = g[i + 2] = static_cast<std::uint8_t>((c[0] + c[1] + c[2]) / 3);
        g[i + 3] = c[3];
    }
    put(was, grey + 0x80, g.data(), g.size());
}

// "Blue" on the sheet: 4 bits a point, 1,024 wide; names lie two on each other, the even ones in the low two bits.
void write_name(std::uint32_t sheet) {
    std::uint32_t offset = 0, bytes = 0;
    const std::uint8_t *p = dw2::extra(label, offset, bytes);
    if (!p || bytes < 128 * 24) return;
    const std::uint32_t points = sheet + 0x10 + ld16(sheet + 0x1C), top = (kCell >> 4) * 24, left = ((kCell >> 1) & 7) * 128;
    for (std::uint32_t y = 0; y < 24; ++y)
        for (std::uint32_t x = 0; x < 128; x += 2) st8(points + (top + y) * 512 + (left + x) / 2, static_cast<std::uint8_t>(p[y * 128 + x] | p[y * 128 + x + 1] << 4));
}

void put_all_back() {
    g_host_label = 0;
    back(g_drawn);
    back(g_list);
    back(g_battle);
    if (g_is) write(kRecords + kRecord * kHost, g_hosts.data(), kRecord);
    g_is = g_offered = false;
}

void listed(std::uint32_t mode, std::uint32_t whose) {
    std::uint32_t offset = 0, bytes = 0;
    if (g_list.empty()) put_all_back();   // (the first time: from the battle before)
    if ((mode != 0xFu && mode != 0x11u) || whose || !dw2::extra(model, offset, bytes)) return;
    const std::uint32_t n = ld32(kCount);
    if (n > 41u) return;
    for (std::uint32_t i = 0; i < n; ++i)
        if (ld32(kList + 4 * i) == kBlue) return;
    know();
    if (g_list.empty()) {
        put(g_list, kNameText, "Blue", 5);
        put<std::uint32_t>(g_list, kNames + 4 * kName, kNameText);
        put<std::uint8_t>(g_list, kPeople + kPerson * kBlue, kName);
        put<std::uint8_t>(g_list, kPeople + kPerson * kBlue + 2, kSpareFace);
        put<std::uint8_t>(g_list, kForces + kBlue, 3);   // no kingdom
        put(g_list, kRecords + kRecord * kBlue, g_own.data(), kRecord);
        put_face(g_list, kSpareFace);
    }
    st32(kList + 4 * n, kBlue);
    st32(kCount, n + 1);
    g_offered = true;
}

void drawn(Cpu &c) {
    back(g_drawn);
    if (!g_offered || c.r[4].w[0] != kBlue) return;
    // The picture that is shown is that of body kHost (with the other clothes, 41 further on).
    c.r[4].d[0] = kHost;
    const std::uint32_t number = ld32(kLook) ? kHost + 41u : kHost;
    std::uint32_t offset = 0, bytes = 0;
    const std::uint8_t *p = dw2::extra(figure, offset, bytes);
    const std::uint32_t picture = ld32(kFigures + 4 * number), colours = ld32(kFigurePalettes + 4 * number);
    if (!p || bytes < kFigureBytes + kPaletteBytes || !picture || !colours) return;
    put(g_drawn, picture + 0x80, p, kFigureBytes);
    put(g_drawn, colours + 0x80, p + kFigureBytes, kPaletteBytes);
}

void become() {
    const std::uint32_t body = kBodies + kBody * kHost, person = kPeople + kPerson * kHost, record = kRecords + kRecord * kHost;
    read(record, g_hosts.data(), kRecord);
    read(person, g_host_person.data(), kPerson);
    read(body, g_host_body.data(), kBody);
    g_is = true;
    write(record, g_own.data(), kRecord);
    put(g_battle, kNameText, "Blue", 5);
    g_host_name = ld32(kNames + 4 * kHost);
    put<std::uint32_t>(g_battle, kNames + 4 * kHost, kNameText);
    put_face(g_battle, kHost);
    // His model, texture and movements. The places are those of a body's row: which of its files each is.
    constexpr struct { int number; std::uint32_t places[4]; std::uint32_t count; } kOurs[] = {{model, {0, 1}, 2}, {texture, {2, 3, 4, 5}, 4}, {moves, {6}, 1}, {attacks, {7}, 1}, {motions, {8}, 1}};
    for (std::size_t i = 0; i < std::size(kOurs); ++i) {
        std::uint32_t offset = 0, bytes = 0;
        if (!dw2::extra(kOurs[i].number, offset, bytes)) continue;
        const std::uint32_t row = kFiles + 16u * kSpareFiles[i];
        put<std::uint32_t>(g_battle, row, disc::kExtraBase + offset / disc::kSector - ld32(kBigFile));
        put<std::uint32_t>(g_battle, row + 4, (bytes + disc::kSector - 1) / disc::kSector);
        put<std::uint32_t>(g_battle, row + 8, bytes);
        for (std::uint32_t k = 0; k < kOurs[i].count; ++k) put<std::uint16_t>(g_battle, body + kBodyFiles + 2 * kOurs[i].places[k], kSpareFiles[i]);
    }
    // Game Over and the page of points: the places move so that Gan Ning's number leads to Blue's.
    for (const auto &[at, sectors, number] : {std::array{kGameOver, kGameOverSectors, static_cast<std::uint32_t>(game_over)}, std::array{kPoints, kPointsSectors, static_cast<std::uint32_t>(points)}}) {
        std::uint32_t offset = 0, bytes = 0;
        if (dw2::extra(static_cast<int>(number), offset, bytes)) put<std::uint32_t>(g_battle, at, disc::kExtraBase + offset / disc::kSector - ld32(kBigFile) - kHost * sectors);
    }
    std::fprintf(stderr, "[blue] chosen\n");
}

// Gan Ning's own face, which Blue's has taken the place of, for another number.
void put_host_face(std::uint32_t body) {
    for (const std::uint32_t table : {kFaces, kFacePalettes, kFacePalettes + 4}) {
        const std::uint32_t step = table == kFaces ? 4 : 8, from = ld32(table + step * kHost) + 0x80, to = ld32(table + step * body);
        for (const Block &k : g_battle)
            if (k.at == from && to) {
                const std::vector<std::uint8_t> was = k.was;
                put(g_battle, to + 0x80, was.data(), was.size());
                break;
            }
    }
}

// The armies are there: Gan Ning, if he is among them, must neither look like Blue nor bear his name.
void armies() {
    std::array<bool, kPersons> people{};
    std::array<bool, 59> bodies{};
    std::array<bool, 256> names{};
    const auto each = [](auto &&f) {
        for (std::uint32_t i = 0; i < 2 * 255; ++i)
            if (const std::uint32_t r = kUnits + 32 * i; ld8(r + 0x10)) f(r + 10), f(r + 12);
    };
    const auto look = [&](std::uint32_t at) {
        if (const std::uint32_t p = ld16(at); p < kPersons) {
            people[p] = true, names[ld8(kPeople + kPerson * p)] = true;
            if (const std::uint32_t b = ld8(kPeople + kPerson * p + 2); b < bodies.size()) bodies[b] = true;
        }
    };
    each(look);
    if (const std::uint32_t second = ld32(kSecond); (ld32(kModeFlags) & 0x400u) && second < 41u) {   // player 2's officer is here too, and in his own clothes
        people[second] = bodies[second] = names[ld8(kPeople + kPerson * second)] = true;
        for (std::size_t i = 0; i < std::size(kSpareFiles); ++i) {
            if (kSpareBodies[i] != second) continue;
            const std::uint32_t from = kFiles + 16u * kSpareFiles[i], to = kFiles + 16u * kOtherFile;
            for (std::uint32_t k = 0; k < 12; k += 4) put<std::uint32_t>(g_battle, to + k, ld32(from + k));
            for (std::uint32_t k = 0; k < 12; k += 4)
                for (const Block &b : g_battle)
                    if (b.at == from + k && b.was.size() == 4) {
                        std::uint32_t was = 0;
                        std::memcpy(&was, b.was.data(), 4);
                        put<std::uint32_t>(g_battle, from + k, was);
                        break;
                    }
            const std::uint32_t files = kBodies + kBody * kHost + kBodyFiles;
            for (std::uint32_t k = 0; k < 9; ++k)
                if (ld16(files + 2 * k) == kSpareFiles[i]) put<std::uint16_t>(g_battle, files + 2 * k, kOtherFile);
        }
    }
    for (std::uint32_t i = 0; i < 8; ++i)
        if (const std::uint32_t b = ld8(0x002D0238u + i); b < bodies.size()) bodies[b] = true;
    if (people[kHost]) {
        // He takes the whole place of an officer who is not here, person and body: a body below 41 moves by its own list,
        // which goes by the weapon of the person of the same number.
        std::uint32_t place = 40;
        while (place && (people[place] || bodies[place] || place == 12 || place == 13)) --place;
        if (place) {
            put(g_battle, kBodies + kBody * place, g_host_body.data(), kBody);
            put(g_battle, kPeople + kPerson * place, g_host_person.data(), kPerson);
            put<std::uint8_t>(g_battle, kPeople + kPerson * place + 2, static_cast<std::uint8_t>(place));
            each([&](std::uint32_t at) {
                if (ld16(at) == kHost) st16(at, static_cast<std::uint16_t>(place));
            });
            people[place] = true;
            put_host_face(place);
            std::fprintf(stderr, "[blue] Gan Ning is here too, as number %u\n", place);
        }
    }
    // Whoever else bears his name (he, or DW2's Gan Ning) gets it by another number, one that nobody here has.
    std::uint32_t name = 255;
    while (name > 60 && (names[name] || name == 220)) --name;   // (220: the bodyguards)
    for (std::uint32_t p = 0; p < kPersons; ++p)
        if (people[p] && p != kHost && ld8(kPeople + kPerson * p) == kHost) {
            g_host_label = name;
            put<std::uint32_t>(g_battle, kNames + 4 * name, g_host_name);
            put<std::uint8_t>(g_battle, kPeople + kPerson * p, static_cast<std::uint8_t>(name));
        }
}

void saved() {
    if (!g_is) return;
    const std::uint32_t record = kRecords + kRecord * kHost;
    read(record, g_own.data(), kRecord);
    write(record, g_hosts.data(), kRecord);
    if (std::FILE *f = std::fopen(path().c_str(), "wb")) std::fwrite(g_own.data(), 1, kRecord, f), std::fclose(f);
    std::fprintf(stderr, "[blue] his record is saved\n");
}

}  // namespace

bool on_break(Cpu &c, std::uint32_t pc) {
    switch (pc) {
    case kListed:
        c.r[2].d[0] = 1;
        listed(c.r[20].w[0], c.r[16].w[0]);
        return true;
    case kFigure:
        c.r[6].d[0] = static_cast<std::uint64_t>(static_cast<std::int64_t>(static_cast<std::int32_t>(ld32(kLook))));
        drawn(c);
        return true;
    case kChosen: {
        c.r[29].d[0] = static_cast<std::uint64_t>(static_cast<std::int64_t>(static_cast<std::int32_t>(c.r[29].w[0] - 0x80u)));
        const bool he = g_offered && c.r[4].w[0] == kBlue;
        put_all_back();
        if (he) c.r[4].d[0] = kHost, c.r[6].d[0] = 0, become();   // (he has no other clothes)
        return true;
    }
    case kSheet:
        c.r[6].d[0] = 0;
        write_name(c.r[4].w[0]);
        return true;
    case kBanner: {
        const std::uint32_t which = ld32(c.r[16].w[0]);
        std::uint32_t where = ld32(kBanners), offset = 0, bytes = 0;
        if (g_is && which == kBannerNumber && dw2::extra(defeated, offset, bytes)) where = disc::kExtraBase + offset / disc::kSector - ld32(kBigFile) - which * kBannerSectors;
        c.r[3].d[0] = which;
        c.r[17].d[0] = where;
        return true;
    }
    case kLabel:
        c.r[13].d[0] = c.r[7].d[0];
        if (c.r[4].w[0] == 0) {
            const std::uint32_t which = c.r[5].w[0];
            if ((g_is && which == kHost) || (g_offered && which == kName)) c.r[5].d[0] = kCell;
            else if (g_host_label && which == g_host_label) c.r[5].d[0] = kHost;
        }
        return true;
    case kSaved:
        c.r[31].d[0] = ld64(c.r[29].w[0] + 0x50u);
        saved();
        return true;
    case kMenuAnswer: case kStageCue: put_all_back(); return false;
    default: return false;
    }
}
// After the others have done theirs.
void after_break(std::uint32_t pc) {
    if (pc == kArmyCue && g_is) armies();
}

}  // namespace ps2::blue
