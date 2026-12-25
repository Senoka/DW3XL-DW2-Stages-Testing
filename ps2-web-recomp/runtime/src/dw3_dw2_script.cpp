// DW3 XL: what happens in the battles of Dynasty Warriors 2's stages (dw3_dw2.cpp calls step() once a frame).
//
// The two games' armies march and fight by the same code; what a DW2 battle has besides is a program for each stage and
// side (scenario_<stage>_<side>, from 0x268270 of SLUS_200.79; read from research/dw2-decompiled). It calls the hidden
// armies in, lets those go that wait (a record's delay of 65535 is "until the program says so"), gives new orders when a
// general falls, and makes armies change sides or leave. All of that is here, in DW2's own numbers. Left out: its
// messages and scenes, falling rocks and fire as things to see, and officers who are made as strong as the player.
//
// Side 0 is the player's in both games. s1(4) below is record 4 of the enemy, as in DW2's code.
// PS2_DW2_LOG=1 tells what happens and when; PS2_DW2_HURRY=n: the clock of these programs runs n times as fast (tests).
#include "ps2/memory.hpp"

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

namespace ps2::dw2 {

namespace {

constexpr std::uint32_t kSquads = 0x002F2570u, kUnits = 0x002FB4E0u, kWays = 0x00301DC0u, kBlocks = 0x00300DC0u, kArmies = 0x00331300u, kBases = 0x002F24B0u;
constexpr std::uint32_t kClock = 0x00334900u, kBeaten = 0x00334944u, kPlayer = 0x0033496Cu;
// A squad: +4 x, +8 z, +0x22 +0x23 its block, +0x26 +0x27 the one it is in, +0x2A men, +0x2E its leader's health, +0x30 +0x32 all
// its health, +0x34 side, +0x36 what it does (0 marches, 3 4 leaves, 5 fights), +0x37 has been where +5 of its record says,
// +0x38 whom it fights, +0x39 its place among those with people (0x4A none), +0x3B +0x3C a detour, +0x3D gone, +0x3E its army.
// A record: +5 a block to go to first, +0xA leader, +0x10 men, +0x11 its army's leader, +0x12 rank, +0x13 kind, +0x14 order,
// +0x15 0 there, 1 2 4 hidden, 3 marches by the program, 5 has changed sides, +0x16 the order's squad, +0x1A seconds to wait.
constexpr std::uint32_t kPeople = 1360;   // places in the pool of people (settings.cpp kMaxPool)
constexpr std::uint8_t kNobody = 0xFF, kNoPeople = 0x4A;

struct Id { int side, i; };
Id s0(int i) { return {0, i}; }
Id s1(int i) { return {1, i}; }

struct State {
    int stage = -1, side = 0;
    std::array<bool, 32> did{};
    int timer = 0, trap = -1, trap_until = -1;   // the block (x << 4 | z) where the player's squads wear away, until this enemy falls
    int frame = 0;
} g;

std::uint32_t squad(Id q) { return kSquads + static_cast<std::uint32_t>(q.side * 255 + q.i) * 0x48u; }
std::uint32_t record(Id q) { return kUnits + static_cast<std::uint32_t>(q.side * 255 + q.i) * 32u; }
int army(Id q) { return static_cast<int>(ld8(squad(q) + 0x3E)); }
std::uint32_t army_at(int side, int n) { return kArmies + static_cast<std::uint32_t>(side) * 0x1B00u + static_cast<std::uint32_t>(n) * 0x240u; }
bool there(Id q) { return ld8(squad(q) + 0x3D) == 0; }
// The game's own word that a battle is over (0x174F90 with 0x1F): 2 won, 3 lost. First in its list of what is to be said and done.
void verdict(std::uint32_t which) {
    constexpr std::uint32_t kList = 0x00364A90u, kCount = 0x003651EEu, kFlags = 0x002D8170u - 0x7A74u;
    if (ld32(kFlags) & 0x40u) return;   // (it has been said)
    const std::uint32_t n = std::min<std::uint32_t>(ld16(kCount), 0x3Fu);
    for (std::uint32_t i = n; i-- > 0;) for (std::uint32_t k = 0; k < 0x18; k += 4) st32(kList + (i + 1) * 0x18 + k, ld32(kList + i * 0x18 + k));
    const std::uint32_t row[6] = {which, 0, 0, 0, 1, 0x1F};
    for (std::uint32_t k = 0; k < 6; ++k) st32(kList + 4 * k, row[k]);
    st16(kCount, static_cast<std::uint16_t>(n + 1)), st32(kFlags, ld32(kFlags) | 0x40u);
}
bool out_of_sight(Id q) { return ld8(squad(q) + 0x39) >= kNoPeople; }
bool waiting(Id q) { const auto a = ld8(record(q) + 0x15); return a == 1 || a == 2 || a == 4; }
// Beaten: who has not been called in yet is not.
bool fallen(Id q) { return !waiting(q) && (!there(q) || static_cast<std::int16_t>(ld16(squad(q) + 0x2E)) <= 0); }
int block(Id q) { return static_cast<int>(ld8(squad(q) + 0x22) << 4 | ld8(squad(q) + 0x23)); }
float at(Id q, std::uint32_t o) { return std::bit_cast<float>(ld32(squad(q) + o)); }
int now() {
    static const int hurry = [] { const char *e = std::getenv("PS2_DW2_HURRY"); return e ? std::max(std::atoi(e), 1) : 1; }();
    return static_cast<int>(ld32(kClock)) * hurry;
}
int beaten() { return static_cast<int>(ld16(kBeaten)); }
int player() { return static_cast<int>(ld32(kPlayer)); }
bool plays(int person) { return static_cast<int>(ld16(record(s0(player())) + 0xA)) == person; }
int player_block() {
    const Id me = s0(player());
    return static_cast<int>(at(me, 4) / 5000.0f) << 4 | static_cast<int>(at(me, 8) / 5000.0f);
}
// Squads of a side in a block.
int in_block(int side, int where) {
    int n = 0;
    for (int i = 0; i < 255; ++i) n += there({side, i}) && block({side, i}) == where;
    return n;
}
bool holds(int side, int x, int z) { return (ld8(kWays + 33u * static_cast<std::uint32_t>(2 * x + 1) + static_cast<std::uint32_t>(2 * z + 1)) & (side ? 0x20u : 0x10u)) != 0; }

template <class F> void each(int side, F &&f) { for (int i = 0; i < 255; ++i) if (ld8(record({side, i}) + 0x10)) f(Id{side, i}); }
template <class F> void each_of(Id leader, F &&f) { const int n = army(leader); each(leader.side, [&](Id q) { if (army(q) == n) f(q); }); }

int morale(Id q) { return static_cast<std::int16_t>(ld16(army_at(q.side, army(q)) + 0x232)); }
void set_morale(int side, int n, int to) {   // 0x1593F0
    const std::uint32_t a = army_at(side, n);
    if (ld8(a + 0x222) || waiting({side, static_cast<int>(ld8(a + 0x220))})) return;
    st16(a + 0x230, static_cast<std::uint16_t>(std::clamp(to, 1, 899)));
}
void set_morale(Id q, int to) { set_morale(q.side, army(q), to); }
void more_morale(Id q, int by) { set_morale(q, morale(q) + by); }
void all_morale(int side, int by) {
    for (int n = 0; n < 12; ++n) if (const Id q{side, static_cast<int>(ld8(army_at(side, n) + 0x220))}; q.i < 255 && ld8(record(q) + 0x10) && army(q) == n) set_morale(side, n, morale(q) + by);
}
// The enemy armies that an army is fighting with, a bit each.
unsigned contact(Id leader) {
    unsigned mask = 0;
    each_of(leader, [&](Id q) { if (const auto who = ld8(squad(q) + 0x38); there(q) && ld8(squad(q) + 0x36) == 5 && who < 255) mask |= 1u << (army({q.side ^ 1, static_cast<int>(who)}) & 31); });
    return mask;
}
int best_morale(int side, unsigned armies) {
    int best = 0;
    for (int n = 0; n < 12; ++n) if (armies >> n & 1) best = std::max(best, static_cast<int>(static_cast<std::int16_t>(ld16(army_at(side, n) + 0x232))));
    return best;
}
// In trouble: its leader fights an enemy whose morale is three stars or more above his (army_data_calc).
bool trouble(Id q) { return !fallen(q) && there(q) && ld8(squad(q) + 0x36) == 5 && best_morale(q.side ^ 1, contact(q)) / 100 - morale(q) / 100 >= 3; }

void tell(const char *what, Id q) {
    if (std::getenv("PS2_DW2_LOG")) std::fprintf(stderr, "[script] %.1f s: %s (side %d, #%d, person %u)\n", now() / 60.0, what, q.side, q.i, ld16(record(q) + 0xA));
}

// The hidden squads of an army come in (0x176450 for each).
void reveal(Id leader, unsigned kind) {
    const int n = army(leader);
    if (n >= 12) return;
    const Id first{leader.side, static_cast<int>(ld8(army_at(leader.side, n) + 0x220))};
    if (ld8(record(first) + 0x15) == kind) st32(army_at(leader.side, n) + 0x228, ld32(kClock));
    int came = 0;
    each_of(leader, [&](Id q) {
        const std::uint32_t s = squad(q), r = record(q);
        if (ld8(r + 0x15) != kind || !ld8(s + 0x2A)) return;
        st8(s + 0x3D, 0), st8(r + 0x15, 0);
        const std::uint32_t side = static_cast<std::uint32_t>(q.side), men = ld8(s + 0x2A);
        const std::uint32_t a = kBlocks + ld8(s + 0x22) * 0x100u + ld8(s + 0x23) * 0x10u, b = kBlocks + ld8(s + 0x26) * 0x100u + ld8(s + 0x27) * 0x10u;
        st8(a + 8 + side, ld8(a + 8 + side) + 1), st8(a + 10 + side, ld8(a + 10 + side) + men);
        st8(b + 4 + side, ld8(b + 4 + side) + 1), st32(b, ld32(b) | 1u << (ld8(s + 0x2B) & 31));
        if (ld8(r + 0x14) == 5 && ld8(s + 0x3F) < 16) st32(kBases + ld8(s + 0x3F) * 0xCu + 4, ld32(kClock));
        ++came;
    });
    if (came) tell(("reinforcements, " + std::to_string(came) + " squads").c_str(), leader);
}
void leave(Id q) { if (there(q)) st8(squad(q) + 0x36, 4); }   // (a squad out of sight is gone at once, one with people runs)
void leave_all(Id leader) { tell("leaves the field", leader); each_of(leader, [](Id q) { if (ld8(record(q) + 6)) leave(q); }); }

// An army of side 0 changes sides: its squads take the places of their doubles, in the same records of side 1 (0x175A30).
// Those with people on the field: they go too, each of them, and the place their squad has there.
void go_over(int n) {
    for (int i = 0; i < 255; ++i) {
        const Id q = s0(i), to = s1(i);
        if (!ld8(record(q) + 0x10) || army(q) != n || i == player()) continue;
        const std::uint32_t from = squad(q), at = squad(to);
        if (there(q)) {
            const std::uint32_t mine = ld32(at), of = ld8(at + 0x3E);
            for (std::uint32_t k = 4; k < 0x48; k += 4) st32(at + k, ld32(from + k));
            st32(at, mine), st8(at + 0x3E, of), st8(at + 0x34, 1), st8(at + 0x3B, 0), st8(at + 0x3C, kNobody), st8(at + 0x36, 0), st8(at + 0x38, kNobody);
            st8(record(to) + 0x15, 0);
            each(1, [&](Id foe) { if (ld8(squad(foe) + 0x38) == static_cast<std::uint32_t>(i)) { st8(squad(foe) + 0x38, kNobody); if (ld8(squad(foe) + 0x36) == 5) st8(squad(foe) + 0x36, 0); } });   // (who fought him has nobody to fight)
            const std::uint32_t men = ld8(from + 0x2A), a = kBlocks + ld8(from + 0x22) * 0x100u + ld8(from + 0x23) * 0x10u, b = kBlocks + ld8(from + 0x26) * 0x100u + ld8(from + 0x27) * 0x10u;
            const auto move = [](std::uint32_t row, std::uint32_t by) { st8(row, ld8(row) - std::min<std::uint32_t>(by, ld8(row))), st8(row + 1, ld8(row + 1) + by); };
            move(a + 8, 1), move(a + 10, men), move(b + 4, 1);
            const std::uint32_t was = army_at(0, n), is = army_at(1, static_cast<int>(of));
            if (ld8(was + 0x220) == static_cast<std::uint32_t>(i)) {
                st16(is + 0x232, ld16(was + 0x232)), st16(is + 0x230, ld16(was + 0x232)), st32(is + 0x228, ld32(kClock));
                st8(was + 0x222, 1), st16(was + 0x230, 1), st32(was + 0x22C, ld32(kClock));
            }
            if (const std::uint32_t place = ld8(from + 0x39); place < 0x48) {
                const std::uint32_t slot = ld32(0x002D0650u) + place * 0x1C0u + 100 * 4;   // (patch_elf.py wide_members: rows of 100 people, then the squad's own bytes, +0x24 on in the original)
                st32(slot, mine), st8(slot + 8, 1);
                const std::uint32_t pool = ld32(0x002D0640u);   // (people only: the list of what moves has horses and things in it, too)
                for (std::uint32_t k = 0, row = ld32(0x00302620u) + 0xC; k < 1019; ++k, row += 0x70)
                    if (const std::uint32_t who = ld32(row); who >= pool && who < pool + kPeople * 0x290u && (who - pool) % 0x290u == 0 && ld8(who + 0x238) == place && ld8(who + 0x234) == 0 && ld8(who + 0x239) == static_cast<std::uint32_t>(i))
                        st8(who + 0x234, 1);
            }
            st8(from + 0x36, 4), st8(from + 0x3D, 1), st8(from + 0x2A, 0), st16(from + 0x2E, 0), st16(from + 0x30, 0), st16(from + 0x32, 0), st8(from + 0x38, kNobody), st8(record(q) + 0x15, 5);
        } else if (ld8(record(q) + 0x15) != 5) {
            st8(at + 0x3D, 1), st8(at + 0x2A, 0), st8(record(to) + 0x15, 0), st8(record(q) + 0x15, 0);
        }
    }
}
void change_sides(Id leader) {
    tell("changes sides", leader);
    go_over(army(leader));
}

void order(Id q, unsigned what) { st8(record(q) + 0x14, what); }
void target(Id q, int whom) { st8(record(q) + 0x16, static_cast<std::uint32_t>(whom)); }
void go(Id q, int where) { st8(record(q) + 5, static_cast<std::uint32_t>(where)), st8(squad(q) + 0x37, 0); }
void march(Id q, int where) { go(q, where), st8(record(q) + 0x15, 3); }
void appear(Id q, unsigned what) { st8(record(q) + 0x15, what); }
bool holding(Id q) { const auto o = ld8(record(q) + 0x14); return o == 2 || o == 7; }
void attack(Id leader) { tell("attacks", leader); each_of(leader, [](Id q) { if (holding(q)) order(q, 1); }); }       // who held their places set out
void set_out(Id leader) { tell("sets out", leader); each_of(leader, [](Id q) { st16(record(q) + 0x1A, 0); }); }           // who waited may go
bool near_by(int side, Id a, auto &&whose) {   // somebody of these is within 8,000 of a
    bool is = false;
    each(side, [&](Id q) { if (there(q) && whose(q) && std::hypot(at(q, 4) - at(a, 4), at(q, 8) - at(a, 8)) <= 8000.0f) is = true; });
    return is;
}
unsigned led_by(Id q) { return ld8(record(q) + 0x11); }
bool inside(Id q, float x0, float x1, float z0, float z1) { return there(q) && at(q, 4) >= x0 && at(q, 4) <= x1 && at(q, 8) >= z0 && at(q, 8) <= z1; }
template <class F> bool any(int side, F &&f) { bool is = false; each(side, [&](Id q) { is = is || f(q); }); return is; }
// Fire on the ships: the squads on them, three of four (scenario_kill_group_3_4).
void burn_ships(int side) {
    tell("the ships burn", {side, 0});
    each(side, [](Id q) {
        const int x = block(q) >> 4, z = block(q) & 15;
        if (!there(q) || q.i == player()) return;
        if (q.i == 0x48 || ((ld8(record(q) + 0x12) == 6 || ld8(record(q) + 0x12) == 7) && x > 1 && x < 10 && z > 7 && z < 12 && std::rand() % 4 < 3)) leave(q);
    });
}

// once(n, condition): true the first time the condition holds.
bool once(int n, bool is) { return !g.did[static_cast<std::size_t>(n)] && is ? g.did[static_cast<std::size_t>(n)] = true : false; }
bool did(int n) { return g.did[static_cast<std::size_t>(n)]; }
void skip(int n) { g.did[static_cast<std::size_t>(n)] = true; }
bool later(int frames) { return now() >= g.timer + frames; }

void yellow_turbans_0() {
    if (!did(1)) {
        if (fallen(s1(1))) skip(1);
        else if (once(1, any(0, [](Id q) { return inside(q, 50000, 55000, 56000, 59800); }))) {
            reveal(s1(1), 1);
            set_morale(s1(1), morale(s0(1)) + 200);
        } else if (in_block(0, 0xAB)) skip(1);
    }
    if (!did(2)) {
        if (fallen(s1(2))) skip(2);
        else if (once(2, any(0, [](Id q) { return inside(q, 65000, 66000, 60000, 68750); }))) set_morale(s1(2), morale(s0(6)) + 200), g.trap = 0xDB, g.trap_until = 2;
    }
}
void yellow_turbans_1() {
    if (once(0, true) && plays(27)) each(1, [](Id q) { if (there(q)) st8(squad(q) + 0x37, 1); });
    if (once(1, fallen(s0(7)))) attack(s0(5));
    if (once(2, fallen(s0(6)))) attack(s0(11));
    if (once(3, fallen(s0(10)))) attack(s0(4));
    if (once(4, (fallen(s0(5)) && fallen(s0(11)) && fallen(s0(4))) || fallen(s0(3)))) {
        tell("everybody attacks", s0(0));
        each(0, [](Id q) { if (ld8(record(q) + 0x14) == 2) order(q, 1), target(q, 0); else if (ld8(record(q) + 0x14) == 7) order(q, 1); });
    }
}
void hu_lao_0() {
    if (!did(3)) {
        const int me = player_block();
        if (fallen(s1(2))) skip(3);
        else if (once(3, ((me >> 4) >= 5 && (me >> 4) < 8 && (me & 15) == 7) || any(0, [](Id q) { return q.i != player() && inside(q, 28000, 38000, 46000, 47000); }))) reveal(s1(2), 1);
    }
    if (once(4, ld8(squad(s1(2)) + 0x3E) != kNobody && fallen(s1(2)))) {   // the first gate is open: the enemy's generals take heart
        static constexpr int theirs[] = {3, 9, 10, 11, 12}, ours[] = {8, 8, 13, 0, 4};
        for (int k = 0; k < 5; ++k) if (const int m = morale(s0(ours[k])) - (k ? 100 : 0); m > morale(s1(theirs[k]))) set_morale(s1(theirs[k]), m);
    }
    if (once(5, block(s0(0)) == 0x7A)) reveal(s1(0), 1);
}
void hu_lao_1() {
    if (once(0, true)) each(0, [](Id q) { if (q.i == 1 || led_by(q) == 1) go(q, 0x68); });
    if (!did(1)) {
        if (plays(12) || did(2)) skip(1);
        else if (once(1, fallen(s0(9)) && fallen(s0(10)) && fallen(s0(12)) && fallen(s0(11)))) attack(s0(200));
    }
    if (!did(2)) {
        if (plays(12) || plays(22) || fallen(s0(200))) skip(2);
        else if (once(2, fallen(s0(1)))) change_sides(s0(200)), set_morale(s1(200), 850);
    }
}
void guan_du_0() {
    if (once(1, now() >= 18000 || contact(s1(2)))) if (!fallen(s1(2))) set_out(s1(2));
    if (once(2, fallen(s1(1)) || fallen(s0(15)))) g.timer = now(), set_out(s1(0));
    if (!did(3)) {
        if (plays(11) || fallen(s1(6)) || fallen(s1(7))) skip(3), skip(6), skip(7);
        else if (did(2) && later(7200) && in_block(1, 0x83)) g.timer = now(), skip(3);
    }
    if (once(4, fallen(s1(6)) && out_of_sight(s1(0)))) {
        all_morale(1, -300);
        tell("everybody attacks", s0(0));
        each(0, [](Id q) { if (const auto k = ld8(record(q) + 0x13); there(q) && k != 2 && k != 3) order(q, 1), target(q, 0); });
    }
    if (!did(5) && !fallen(s1(12)) && !fallen(s1(13)) && !fallen(s0(18))) {
        const auto his = [](Id q) { return led_by(q) == 18; };
        if (once(5, near_by(0, s1(12), his) || near_by(0, s1(13), his))) leave_all(s1(12));
    }
    if (did(3) && !did(6) && !did(7)) {
        if (fallen(s1(6))) skip(6), skip(7);
        else if (later(3600)) {
            if (std::rand() & 1) reveal(s1(0), 1), skip(7);
            else reveal(s1(0), 2), g.trap = 0xB3, g.trap_until = 141, skip(6);
        }
    }
    if (fallen(s1(1))) for (const int k : {3, 5, 18}) each_of(s0(k), [](Id q) { if (there(q)) st8(squad(q) + 0x37, 1); });
}
void guan_du_1() {
    if (once(1, trouble(s0(1)) || fallen(s0(1)))) set_out(s0(2));
    if (!did(2) && !fallen(s1(18)) && !fallen(s0(12)) && !fallen(s0(13)))
        if (once(2, near_by(0, s1(18), [](Id q) { return led_by(q) == 12 || led_by(q) == 13; }))) leave_all(s1(18));
    if (once(3, plays(18) || contact(s0(2)))) if (!plays(18)) set_out(s0(0));
    if (!did(4)) {
        if (plays(18) || fallen(s0(6))) skip(4);
        else if (out_of_sight(s0(0)) && any(0, [](Id q) { return there(q) && army(q) == army(s0(0)) && block(q) == 0x93; })) skip(4);
    }
    if (once(5, fallen(s0(6)) && out_of_sight(s0(0)))) skip(6), all_morale(0, -300);
    if (once(6, did(4) && (fallen(s1(1)) || fallen(s1(2)) || fallen(s1(4)) || fallen(s1(15))))) {
        skip(5), reveal(s1(12), 1);
        each_of(s0(6), leave);
        all_morale(0, -300);
    }
    if (once(7, did(5) || did(6))) {
        tell("everybody attacks", s1(0));
        each(1, [](Id q) { if (const auto o = ld8(record(q) + 0x14); there(q) && o != 4 && o != 5) order(q, 1), target(q, 0); });
        change_sides(s0(200));
    }
}
void chang_ban_0() {
    if (once(1, contact(s0(1))) && morale(s0(1)) < morale(s1(3))) set_morale(s0(1), morale(s1(3)));
    if (once(2, contact(s0(2))) && morale(s0(2)) < morale(s1(11))) set_morale(s0(2), morale(s1(11)));
    if (once(3, contact(s0(3))) && morale(s0(3)) < morale(s1(2))) set_morale(s0(3), morale(s1(2)));
    if (once(4, block(s0(0)) == 0xC6 || (fallen(s1(2)) && fallen(s1(3))) || now() > 17999)) {   // Cao Cao comes: over the bridge, everybody
        for (const int k : {0, 1, 4, 5, 7}) reveal(s1(k), 2);
        march(s1(15), 0x7F);
        tell("everybody makes for the river", s0(0));
        each(0, [](Id q) { if (there(q) && ld8(record(q) + 0x14) != 5 && q.i != player()) march(q, q.i == 3 ? 0xC5 : 0xBE), order(q, 7); });
    }
    if (once(5, block(s0(0)) == 0xC5)) {}
    if (once(6, did(5) && block(s0(3)) == 0xC5 && in_block(1, 0xC4))) set_morale(s0(3), 850);   // Zhang Fei on the bridge
    if (once(7, any(0, [](Id q) { return there(q) && !ld8(record(q) + 0x15) && !led_by(q) && block(q) == 0xBE; }))) g.timer = now();
    if (once(8, did(7) && later(36000))) {
        reveal(s0(13), 1), reveal(s0(0), 1), all_morale(0, 200);
        each(0, [](Id q) { if (there(q)) st8(squad(q) + 0x37, 1), appear(q, 0); });
    }
    if (once(9, did(4) && there(s1(15)) && block(s1(15)) == static_cast<int>(ld8(record(s1(15)) + 5)))) leave(s1(15));
}
void chang_ban_1() {
    static constexpr int ours[] = {1, 2, 3}, theirs[] = {3, 11, 2};
    for (int k = 0; k < 3; ++k) if (once(1 + k, contact(s1(ours[k])))) if (const int m = morale(s0(theirs[k])) + 200; morale(s1(ours[k])) < m) set_morale(s1(ours[k]), m);
    if (once(4, block(s1(0)) == 0xC6 || fallen(s0(2)) || fallen(s0(3)) || now() > 35999)) {
        for (const int k : {1, 4, 5, 7}) reveal(s0(k), 2);
        tell("everybody makes for the river", s1(0));
        each(1, [](Id q) {
            if (!there(q) || ld8(record(q) + 0x14) == 5) return;
            march(q, q.i == 3 ? 0xC5 : 0xFC);
            if (q.i == 3) order(q, 7), st8(record(q) + 0x12, ld8(record(q) + 0x12) == 7 ? 6 : ld8(record(q) + 0x12));
        });
    }
    if (once(5, block(s1(0)) == 0xC5)) {}
    if (once(6, did(5) && block(s1(3)) == 0xC5 && in_block(0, 0xC4))) set_morale(s1(3), 850), order(s1(3), 7);
    if (once(7, there(s1(0)) && block(s1(0)) == 0xFC)) tell("Liu Bei has escaped: lost", s1(0)), verdict(3);
    if (did(4) && !did(7)) each(1, [](Id q) { if (q.i && there(q) && block(q) == 0xFC) leave(q); });
}
void chi_bi_0() {
    if (once(1, beaten() >= 100 || now() >= 54000)) {
        reveal(s0(2), 1);
        if (!fallen(s1(6)) && !plays(7)) reveal(s0(2), 2);
        go(s0(7), 0xAA);
        for (const int k : {10, 11}) each_of(s1(k), [](Id q) { if (const auto o = ld8(record(q) + 0x14); !there(q) && (o == 1 || o == 2)) order(q, 1), target(q, 2); });
    }
    if (!did(2)) {
        if (fallen(s1(10)) || fallen(s1(11)) || fallen(s1(6))) skip(2);
        else if (once(2, trouble(s1(6)))) for (const int k : {10, 11}) each_of(s1(k), [](Id q) { if (there(q) && ld8(record(q) + 0x14) == 2) order(q, 1), go(q, block(s1(6))); });
    }
    if (once(3, fallen(s0(7)))) skip(4), skip(5), skip(6);
    if (once(4, did(1) && !fallen(s0(1)) && block(s0(7)) == 0xAA)) {   // Huang Gai is there with his fire ships
        skip(3), burn_ships(1), all_morale(1, -100), all_morale(0, 100);
        march(s1(0), 0x5D), g.timer = now();
    }
    if (once(5, did(4) && later(18000) && block(s1(0)) == 0x5D && !trouble(s1(0)) && out_of_sight(s1(0)))) {
        g.timer = now(), reveal(s1(8), 2), march(s1(0), 0x0D);
        tell("everybody attacks", s0(0));
        each(0, [](Id q) { if (holding(q)) target(q, 0), order(q, 1); });
    }
    if (once(6, did(5) && there(s1(0)) && block(s1(0)) == 0x0D)) tell("Cao Cao has fled: won", s1(0)), verdict(2);
}
void chi_bi_1() {
    if (once(1, now() > 17999)) {
        reveal(s1(2), 2);
        for (const int k : {10, 11}) each_of(s0(k), [](Id q) { if (const auto o = ld8(record(q) + 0x14); !there(q) && (o == 1 || o == 2)) order(q, 1), target(q, 2); });
        go(s1(7), 0xAA);
    }
    if (once(2, fallen(s1(7)))) skip(3), skip(1);
    else if (once(3, did(1) && !fallen(s1(1)) && block(s1(7)) == 0xAA)) {
        skip(2), burn_ships(0), all_morale(0, -200), all_morale(1, 200);
        if (player() != 0) march(s0(0), 0x5D);
        g.timer = now();
    }
}
void he_fei_0() {
    if (once(1, trouble(s0(3)) || now() > 10799)) {
        if (did(2)) g.timer = now();
        more_morale(s0(3), 100);
        march(s0(9), block(s0(3)));
    }
    if (!did(2)) {
        const bool two = trouble(s0(2)) && !plays(7), five = trouble(s0(5)) && !plays(24);
        if (once(2, two || five || now() > 17999)) {
            if (did(1)) g.timer = now();
            const Id whom = five ? s0(5) : s0(2);
            each_of(s0(7), [&](Id q) { if (ld8(record(q) + 0x14) == 2 && q.i != player()) march(q, block(whom)); });
            if (!plays(7)) more_morale(s0(2), 100);
            if (!plays(24)) more_morale(s0(5), 100);
        }
    }
    if (once(3, did(1) && did(2) && later(3600))) reveal(s1(5), 1), more_morale(s1(5), 100), all_morale(0, -100), g.timer = now();
    if (once(4, did(3) && player() != 0 && ld8(squad(s0(0)) + 0x36) == 5)) {
        reveal(s0(0), 2);
        each(1, [](Id q) { if (ld8(record(q) + 0x14) == 2 && army(q) != army(s1(0))) order(q, 1); });
    }
    if (!did(5)) {
        if (plays(25)) skip(5);
        else if (once(5, did(3) && (!(in_block(1, 0xB7) || in_block(1, 0xB8) || in_block(1, 0xC7) || in_block(1, 0xC8)) || later(3600)))) reveal(s0(6), 1), all_morale(1, -100);
    }
}
void he_fei_1() {
    if (once(1, trouble(s1(3)) || now() > 10799)) {
        if (did(2)) g.timer = now();
        each_of(s1(9), [](Id q) { if (ld8(record(q) + 0x14) == 2) march(q, block(s1(3))); });
    }
    if (once(2, trouble(s1(2)) || trouble(s1(5)) || now() > 17999)) {
        if (did(1)) g.timer = now();
        const Id whom = trouble(s1(5)) ? s1(5) : s1(2);
        each_of(s1(7), [&](Id q) { if (ld8(record(q) + 0x14) == 2) march(q, block(whom)); });
    }
    if (!did(3)) {
        if (plays(22)) skip(3), g.timer = now();
        else if (once(3, did(1) && did(2) && later(3600))) {
            g.timer = now(), reveal(s0(5), 1);
            for (const int k : {9, 7}) each_of(s1(k), [](Id q) { if (ld8(record(q) + 0x14) == 2) order(q, 1), appear(q, 0), st8(squad(q) + 0x37, 1), target(q, 5); });
        }
    }
    if (once(4, did(3) && later(18000))) {
        g.timer = now(), reveal(s1(0), 2);
        each(1, [](Id q) { if (ld8(record(q) + 0x14) == 2 && army(q) != army(s1(0))) order(q, 1); });
    }
    if (once(5, did(4) && later(3600))) reveal(s1(6), 1), more_morale(s1(6), 100), all_morale(0, -100);
}
void yi_ling_0() {
    if (once(1, fallen(s1(2)))) more_morale(s1(3), 300);
    if (once(2, fallen(s1(9)))) set_morale(s1(2), std::max(morale(s1(2)), best_morale(0, contact(s1(2))) + 200));
    if (once(3, fallen(s1(3)))) more_morale(s1(2), 300);
    if (once(4, fallen(s1(2)) || fallen(s0(5)) || now() > 10799)) if (!fallen(s1(2)) && !fallen(s0(5))) reveal(s1(2), 1);
    const bool plan = !fallen(s0(2)) && !fallen(s1(3));
    if (once(5, !plan || fallen(s1(15)))) if (plan) tell("goes to lay the fire", s0(2)), go(s0(2), 0x34);
    if (once(6, !plan)) {}
    else if (once(6, did(5) && (plays(7) ? beaten() > 49 : out_of_sight(s0(2))) && block(s0(2)) == 0x34)) tell("the camps burn", s1(3)), more_morale(s1(3), -200), all_morale(1, -200);
    if (!did(7)) {
        const int b = block(s1(0));
        if (once(7, there(s1(0)) && ld8(squad(s1(0)) + 0x36) == 5 && (b >> 4) >= 1 && (b >> 4) < 3 && (b & 15) > 12 && (b & 15) < 15 && static_cast<int>(ld8(squad(s1(0)) + 0x38)) != player())) g.timer = now();
    }
    if (!did(8)) {
        if (!holds(1, 0, 8) || !holds(1, 1, 15)) skip(8);
        else if (once(8, did(7) && later(18000))) reveal(s1(0), 2);
    }
}
void yi_ling_1() {
    if (once(0, true)) each_of(s0(1), [](Id q) { if (ld8(record(q) + 0x14) != 3) target(q, 5); });
    if (once(1, fallen(s0(2)))) more_morale(s0(3), 200);
    if (once(2, fallen(s0(3)))) more_morale(s0(2), 300);
    const auto fifteen = [](auto &&f) { each(0, [&](Id q) { if (there(q) && (q.i == 15 || led_by(q) == 15) && q.i != player()) f(q); }); };
    if (!did(3)) {
        if (fallen(s1(1)) || fallen(s0(3)) || fallen(s0(15))) skip(3), g.timer = now();
        else if (once(3, contact(s0(1)) >> (army(s1(5)) & 31) & 1)) g.timer = now(), reveal(s1(1), 1), fifteen([](Id q) { march(q, 0x1E), target(q, 1); });
    }
    if (once(4, did(3) && (fallen(s1(2)) || later(3600)))) if (!fallen(s1(2))) reveal(s1(2), 1);
    if (!did(5) && did(4) && !fallen(s1(2)) && !fallen(s0(3))) {
        bool laid = false;
        for (int k = 125; k < 128; ++k) laid = laid || (there(s1(k)) && ld8(squad(s1(k)) + 0x37));
        if (once(5, laid && out_of_sight(s1(2)))) {
            tell("the camps burn", s0(3)), more_morale(s0(3), -200), all_morale(0, -100);
            each_of(s1(2), [](Id q) { if (there(q)) target(q, 3), order(q, 1); });
            fifteen([](Id q) { appear(q, 0), st8(squad(q) + 0x37, 1), target(q, 2); });
        }
    }
    if (once(6, fallen(s1(2)) || (there(s1(2)) && block(s1(2)) == 0x48))) {}
    if (!did(7) && did(6)) {
        if (!holds(0, 0, 8) || !holds(0, 1, 15)) skip(7);
        else if (once(7, block(s0(0)) == 0x2D && any(1, [](Id q) { return there(q) && army(q) == army(s1(0)) && block(q) == 0x2D; }))) reveal(s0(0), 2);
    }
}
void wu_zhang_0() {
    if (!did(1)) {
        if (did(2) || plays(2) || fallen(s1(1)) || fallen(s0(3)) || fallen(s0(4))) skip(1);
        else if (once(1, !in_block(1, 0x9A))) tell("attacks", s0(3)), each_of(s0(3), [](Id q) { if (there(q) && ld8(record(q) + 0x14) == 2) order(q, 1); });
    }
    if (once(2, fallen(s0(2)) || (fallen(s0(1)) && fallen(s0(5))))) attack(s1(1));
    if (!did(3)) {
        if (fallen(s0(3)) || fallen(s1(1))) skip(3);
        else if (once(3, block(s0(3)) == 0xAB)) reveal(s1(1), 1), more_morale(s1(1), 100), attack(s1(1));
    }
    if (!did(4)) {
        if (fallen(s0(2)) || fallen(s0(4)) || fallen(s1(5))) skip(4), skip(6);
        else if (once(4, !holds(1, 0, 10))) g.timer = now(), tell("attacks", s0(2)), each_of(s0(2), [](Id q) { if (there(q) && ld8(record(q) + 0x14) == 2) order(q, 1); });
    }
    if (!did(5)) {
        if (fallen(s1(6))) skip(5);
        else if (once(5, in_block(0, 0x7C) || player_block() == 0x7C)) g.trap = 0x7C, g.trap_until = 6;
    }
    if (!did(6)) {
        if (plays(26) || fallen(s0(4))) skip(6);
        else if (once(6, did(4) && later(1800))) reveal(s0(7), 1), reveal(s0(8), 1);
    }
}
void wu_zhang_1() {
    const auto both = [](auto &&f) { for (const int k : {1, 6}) each_of(s1(k), [&](Id q) { if (there(q) && ld8(record(q) + 0x14) != 5) f(q, k); }); };
    if (once(1, now() >= 10800 || beaten() > 99)) g.timer = now(), tell("draws back", s1(1)), both([](Id q, int k) { march(q, k == 1 ? 0x81 : 0x61); });
    if (once(2, did(1) && later(18000))) {}
    if (!did(3) && did(2)) {
        if (fallen(s1(4))) skip(3);
        else if (once(3, in_block(0, 0x34) || in_block(0, 0xC4))) {
            reveal(s1(7), 1), reveal(s1(8), 1), more_morale(s1(1), 100), more_morale(s1(6), 100);
            both([](Id q, int k) { go(q, k == 1 ? 0xC6 : 0x1A), appear(q, 0), order(q, 1); });
        }
    }
}

// PS2_DW2_DO="fall,side,record,seconds;put,side,record,x,z,seconds" (tests): a squad out of sight is gone, or stands in that block.
void do_as_told() {
    static const char *const told = std::getenv("PS2_DW2_DO");
    if (!told || g.frame % 60) return;
    const int second = g.frame / 60;
    for (const char *c = told; c; c = std::strchr(c, ';')) {
        if (*c == ';') ++c;
        int side = 0, i = 0, x = 0, z = 0, when = 0;
        if (std::sscanf(c, "fall,%d,%d,%d", &side, &i, &when) == 3 && when == second) tell("(test) falls", {side, i}), st8(squad({side, i}) + 0x39, kNoPeople), leave({side, i});
        else if (std::sscanf(c, "put,%d,%d,%d,%d,%d", &side, &i, &x, &z, &when) == 5 && when == second) {
            const std::uint32_t s = squad({side, i});
            tell("(test) is put", {side, i});
            for (const std::uint32_t o : {4u, 0xCu, 0x14u}) st32(s + o, std::bit_cast<std::uint32_t>(static_cast<float>(x * 5000 + 2500))), st32(s + o + 4, std::bit_cast<std::uint32_t>(static_cast<float>(z * 5000 + 2500)));
            for (const std::uint32_t o : {0x22u, 0x26u, 0x28u}) st8(s + o, static_cast<std::uint32_t>(x)), st8(s + o + 1, static_cast<std::uint32_t>(z));
        }
    }
}

constexpr void (*kPrograms[8][2])() = {{yellow_turbans_0, yellow_turbans_1}, {hu_lao_0, hu_lao_1}, {guan_du_0, guan_du_1}, {chang_ban_0, chang_ban_1},
                                       {chi_bi_0, chi_bi_1}, {he_fei_0, he_fei_1}, {yi_ling_0, yi_ling_1}, {wu_zhang_0, wu_zhang_1}};

}  // namespace

// A battle begins on this stage; the player is on DW2's side 0 or 1.
void script_begin(int stage, int side) { g = {}, g.stage = stage, g.side = side; }

// Once a frame.
void script_step() {
    static const bool off = [] { const char *e = std::getenv("PS2_DW2_SCRIPT"); return e && *e == '0'; }();   // (PS2_DW2_SCRIPT=0: without, to compare)
    if (off || g.stage < 0 || g.stage > 7 || ++g.frame < 5) return;
    do_as_told();
    kPrograms[g.stage][g.side]();
    if (g.trap >= 0) {
        if (fallen(s1(g.trap_until))) g.trap = -1;
        else if (g.frame % 2 == 0) each(0, [](Id q) { if (there(q) && out_of_sight(q) && block(q) == g.trap && q.i != player()) if (const auto h = ld16(squad(q) + 0x32); h > 1) st16(squad(q) + 0x32, h - 1); });
    }
}

}  // namespace ps2::dw2
