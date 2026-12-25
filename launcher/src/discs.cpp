#include "discs.hpp"

#include "ps2/image.hpp"

#include <windows.h>
#include <bcrypt.h>
#include <shlobj.h>

#include <algorithm>
#include <chrono>
#include <cstring>
#include <cwctype>
#include <map>
#include <set>

namespace discs {

namespace {

constexpr std::uint32_t kSector = 2048;
constexpr std::uint64_t kDw3Data = 293441536;  // LINKDATA.BNS of the disc Xtreme Legends reads: it uses a table of its own for it

const char *const kXl = "Dynasty Warriors 3: Xtreme Legends (USA, SLUS-20617)";
const char *const kDw3 = "Dynasty Warriors 3 (USA, SLUS-20277)";
const char *const kDw2Program = "BF00877B182803D77AD27F524F27746E5E1187D577973DFB4AF5C2B43CBF5ABD";

struct Entry {
    std::uint32_t sector, size;
};

std::uint32_t u32(const std::uint8_t *p) {
    std::uint32_t v;
    std::memcpy(&v, p, 4);
    return v;
}

std::string upper(std::string s) {
    for (char &c : s)
        if (c >= 'a' && c <= 'z') c = static_cast<char>(c - 32);
    return s;
}

std::wstring lower(std::wstring s) {
    for (wchar_t &c : s) c = static_cast<wchar_t>(std::towlower(c));
    return s;
}

// A CD's raw track (.bin): 2352 bytes a sector, the 2048 that count begin 16 or 24 bytes in. Dynasty Warriors 2 is a CD.
class RawTrack : public ps2::Image {
public:
    RawTrack(std::unique_ptr<ps2::Image> file, std::size_t skip) : file_(std::move(file)), skip_(skip) {}
    std::uint64_t size() const override { return file_->size() / kRaw * kSector; }
    std::size_t read(std::uint64_t offset, void *out, std::size_t bytes) override {
        std::size_t done = 0;
        std::vector<std::uint8_t> raw;
        while (done < bytes) {
            const std::uint64_t at = offset + done, first = at / kSector;
            const std::size_t in = static_cast<std::size_t>(at % kSector), many = std::min<std::size_t>((in + bytes - done + kSector - 1) / kSector, 256);
            raw.resize(many * kRaw);
            const std::size_t got = file_->read(first * kRaw, raw.data(), raw.size()) / kRaw;
            for (std::size_t i = 0; i < got && done < bytes; ++i) {
                const std::size_t from = i ? 0 : in, length = std::min<std::size_t>(kSector - from, bytes - done);
                std::memcpy(static_cast<std::uint8_t *>(out) + done, &raw[i * kRaw + skip_ + from], length);
                done += length;
            }
            if (got < many) break;
        }
        return done;
    }

private:
    static constexpr std::size_t kRaw = 2352;
    std::unique_ptr<ps2::Image> file_;
    std::size_t skip_;
};

std::unique_ptr<ps2::Image> open_image(const fs::path &path, std::string &problem) {
    auto image = ps2::Image::open(path, problem);
    if (!image) return nullptr;
    std::uint8_t mark[6];
    if (image->read(16ull * kSector, mark, 6) == 6 && std::memcmp(mark, "\x01" "CD001", 6) == 0) return image;
    for (const std::size_t skip : {24, 16})
        if (image->read(16ull * 2352 + skip, mark, 6) == 6 && std::memcmp(mark, "\x01" "CD001", 6) == 0) return std::make_unique<RawTrack>(std::move(image), skip);
    return image;
}

// What is in a folder of the disc: its files, or the folders in it.
std::map<std::string, Entry> listed(ps2::Image &image, const Entry &where, bool folders) {
    std::map<std::string, Entry> files;
    const std::uint32_t at = where.sector, size = where.size;
    if (!size || size > (4u << 20)) return files;
    std::vector<std::uint8_t> folder(size);
    if (image.read(static_cast<std::uint64_t>(at) * kSector, folder.data(), size) < size) return files;
    for (std::size_t i = 0; i < size;) {
        const std::size_t length = folder[i];
        if (!length) {
            i = (i / kSector + 1) * kSector;
            continue;
        }
        if (length < 34 || i + length > size) break;
        const std::size_t name_length = folder[i + 32];
        if (((folder[i + 25] & 2) != 0) == folders && name_length > 1 && 33 + name_length <= length) {
            std::string name(reinterpret_cast<const char *>(&folder[i + 33]), name_length);
            files[upper(name.substr(0, name.find(';')))] = {u32(&folder[i + 2]), u32(&folder[i + 10])};
        }
        i += length;
    }
    return files;
}

// The disc's first folder. Nothing in it when it is no disc image.
Entry root_of(ps2::Image &image) {
    std::uint8_t volume[kSector];
    if (image.read(16ull * kSector, volume, kSector) < kSector || std::memcmp(volume, "\x01" "CD001", 6) != 0) return {0, 0};
    return {u32(volume + 158), u32(volume + 166)};
}

std::vector<std::uint8_t> file_bytes(ps2::Image &image, const Entry &entry) {
    std::vector<std::uint8_t> data(entry.size);
    data.resize(image.read(static_cast<std::uint64_t>(entry.sector) * kSector, data.data(), data.size()));
    return data;
}

// MODULES\*.IRX and those in the folders under it: name (KOEISND, KOEISND_2, ...) -> file.
std::map<std::string, std::vector<std::uint8_t>> modules_of(ps2::Image &image, const Entry &root) {
    std::map<std::string, std::vector<std::uint8_t>> modules;
    const auto top = listed(image, root, true);
    const auto it = top.find("MODULES");
    if (it == top.end()) return modules;
    std::vector<Entry> folders{it->second};
    for (const auto &[name, entry] : listed(image, it->second, true)) folders.push_back(entry);
    for (const Entry &folder : folders)
        for (const auto &[name, entry] : listed(image, folder, false)) {
            if (name.size() < 5 || name.substr(name.size() - 4) != ".IRX" || entry.size > (1u << 20)) continue;
            std::string id;
            for (const char c : name.substr(0, name.size() - 4)) id += (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ? c : '_';
            std::string own = id;
            for (int n = 2; modules.count(own); ++n) own = id + "_" + std::to_string(n);
            modules[own] = file_bytes(image, entry);
        }
    return modules;
}

// The disc's serial, "SLES-51234", from the program its SYSTEM.CNF starts.
std::string serial(ps2::Image &image, const std::map<std::string, Entry> &files) {
    const auto it = files.find("SYSTEM.CNF");
    if (it == files.end() || it->second.size > 4096) return "";
    const auto data = file_bytes(image, it->second);
    const std::string text = upper(std::string(data.begin(), data.end()));
    const auto boot = text.find("CDROM0:");
    if (boot == std::string::npos) return "";
    std::string name = text.substr(boot + 7, text.find_first_of("; \r\n", boot) - boot - 7);
    name.erase(std::remove_if(name.begin(), name.end(), [](char c) { return c == '\\' || c == '.' || c == '/'; }), name.end());
    std::replace(name.begin(), name.end(), '_', '-');
    return name.size() > 5 && name.size() < 14 ? name : "";
}

}

std::string sha256(const std::vector<std::uint8_t> &data) {
    std::uint8_t digest[32] = {};
    BCRYPT_ALG_HANDLE algorithm = nullptr;
    if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0) return "";
    BCRYPT_HASH_HANDLE hash = nullptr;
    const bool good = BCryptCreateHash(algorithm, &hash, nullptr, 0, nullptr, 0, 0) == 0
        && BCryptHashData(hash, const_cast<PUCHAR>(data.data()), static_cast<ULONG>(data.size()), 0) == 0 && BCryptFinishHash(hash, digest, 32, 0) == 0;
    if (hash) BCryptDestroyHash(hash);
    BCryptCloseAlgorithmProvider(algorithm, 0);
    if (!good) return "";
    std::string text;
    for (const std::uint8_t b : digest) {
        text += "0123456789ABCDEF"[b >> 4];
        text += "0123456789ABCDEF"[b & 15];
    }
    return text;
}

Disc read(const fs::path &path, const std::string &wanted) {
    Disc disc;
    std::error_code error;
    if (!fs::exists(path, error)) {
        disc.problem = "The file is not there any more.";
        return disc;
    }
    const std::wstring extension = lower(path.extension().wstring());
    for (const wchar_t *packed : {L".zip", L".7z", L".rar"})
        if (extension == packed) {
            disc.problem = "That is a packed file. Unpack it first, then choose the .iso or .chd that was inside.";
            return disc;
        }
    if (extension == L".cso" || extension == L".zso" || extension == L".gz") {
        disc.problem = "That kind of compressed image is not supported. An .iso or a .chd works.";
        return disc;
    }
    if (extension == L".cue") {
        disc.problem = "That is only the list of tracks. Choose the .bin file beside it.";
        return disc;
    }
    auto image = open_image(path, disc.problem);
    if (!image) return disc;
    const Entry root = root_of(*image);
    const auto files = listed(*image, root, false);
    if (files.empty()) {
        disc.problem = "This file is not a PlayStation 2 disc image.";
        return disc;
    }
    const auto xl = files.find("SLUS_206.17"), dw3 = files.find("SLUS_202.77"), data = files.find("LINKDATA.BNS");
    const bool has_dw3 = dw3 != files.end() && data != files.end();
    if (const auto dw2 = files.find("SLUS_200.79"); dw2 != files.end() && xl == files.end()) {
        if (dw2->second.size > (32u << 20) || data == files.end() || sha256(file_bytes(*image, dw2->second)) != kDw2Program)
            disc.problem = "The game on this disc image was changed, or the image is damaged. An unchanged image of Dynasty Warriors 2 (USA, SLUS-20079) works.";
        else disc.kind = Kind::Dw2;
        return disc;
    }
    if (xl == files.end() && !has_dw3) {
        const std::string id = serial(*image, files);
        disc.problem = id.empty() ? "This is a different disc." : "This is a different disc (" + id + ").";
        disc.other = true;
        return disc;
    }
    if (xl == files.end()) {
        if (data->second.size != kDw3Data) {
            disc.problem = std::string("This is another release of Dynasty Warriors 3. Only the USA one works: ") + kDw3 + ".";
            return disc;
        }
        disc.kind = Kind::Dw3;
        return disc;
    }
    if (xl->second.size > (32u << 20)) {
        disc.problem = "This disc image is damaged.";
        return disc;
    }
    disc.program = file_bytes(*image, xl->second);
    if (disc.program.size() != xl->second.size) {
        disc.problem = "This disc image is damaged or not complete.";
        disc.program.clear();
        return disc;
    }
    if (sha256(disc.program) != wanted) {
        disc.problem = "The game on this disc image was changed, or it is another release. An unchanged image of the USA disc (SLUS-20617) works.";
        disc.program.clear();
        return disc;
    }
    if (const auto more = files.find("LINKOVL.BNS"); more != files.end() && more->second.size < (32u << 20)) disc.overlays = file_bytes(*image, more->second);
    if (sha256(disc.overlays) != "D675AE0B1673830F2C57C239E1154524A9A42FD8FDF2D5458D43600F5CE62343") {
        disc.problem = "The game on this disc image was changed, or the image is damaged. An unchanged image of the USA disc (SLUS-20617) works.";
        disc.program.clear();
        disc.overlays.clear();
        return disc;
    }
    disc.modules = modules_of(*image, root);
    disc.kind = has_dw3 && data->second.size == kDw3Data ? Kind::Both : Kind::Xl;
    return disc;
}

std::string take(const fs::path &path, const fs::path &list, const std::string &which, const fs::path &out) {
    std::string problem;
    auto image = open_image(path, problem);
    if (!image) return problem;
    std::vector<std::uint32_t> parts;
    if (std::FILE *f = _wfopen(list.c_str(), L"rb")) {
        char name[16];
        std::uint32_t sector, many;
        while (std::fscanf(f, "%15s %u %u", name, &sector, &many) == 3)
            if (which == name) parts.insert(parts.end(), {sector, many});
        std::fclose(f);
    }
    if (parts.empty()) return "This folder is not complete: game\\dw2 is damaged. Unpack the whole download again.";
    std::FILE *f = _wfopen(out.c_str(), L"wb");
    if (!f) return "The game could not be written. Is the folder read-only, or the drive full?";
    const std::uint32_t count = static_cast<std::uint32_t>(parts.size() / 2);
    bool good = std::fwrite("DW2PARTS", 1, 8, f) == 8 && std::fwrite(&count, 4, 1, f) == 1 && std::fwrite(parts.data(), 4, parts.size(), f) == parts.size();
    std::vector<std::uint8_t> data;
    for (std::size_t i = 0; i < parts.size() && good; i += 2) {
        data.resize(static_cast<std::size_t>(parts[i + 1]) * kSector);
        if (image->read(static_cast<std::uint64_t>(parts[i]) * kSector, data.data(), data.size()) != data.size()) problem = "This disc image is damaged or not complete: " + path.filename().string();
        if (!problem.empty()) break;
        good = std::fwrite(data.data(), 1, data.size(), f) == data.size();
    }
    good = std::fclose(f) == 0 && good;
    return !problem.empty() ? problem : good ? "" : "The game could not be written. Is the drive full?";
}

void search(const fs::path &beside, const std::atomic<bool> &stop, const std::function<void(const fs::path &)> &found) {
    using clock = std::chrono::steady_clock;
    const auto until = clock::now() + std::chrono::seconds(20);
    std::set<std::wstring> been, told;
    std::vector<fs::path> others;

    const auto walk = [&](const fs::path &start, int depth) {
        std::vector<std::pair<fs::path, int>> next{{start, 0}};
        for (std::size_t i = 0; i < next.size(); ++i) {
            const auto [folder, level] = next[i];
            if (stop || clock::now() > until) return;
            if (!been.insert(lower(folder.wstring())).second && level) continue;
            WIN32_FIND_DATAW entry;
            const HANDLE list = FindFirstFileExW((folder / L"*").c_str(), FindExInfoBasic, &entry, FindExSearchNameMatch, nullptr, FIND_FIRST_EX_LARGE_FETCH);
            if (list == INVALID_HANDLE_VALUE) continue;
            do {
                const std::wstring name = entry.cFileName, low = lower(name);
                // (no links, nothing hidden or the system's, no cloud files that would have to be downloaded first)
                if (name == L"." || name == L".." || entry.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_OFFLINE | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS)) continue;
                if (entry.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
                    static const std::set<std::wstring> skip{L"windows", L"program files", L"program files (x86)", L"programdata", L"users", L"appdata", L"node_modules", L"perflogs", L"recovery", L"msocache", L"steamapps", L"xboxgames", L"windowsapps"};
                    if (level < depth && low[0] != L'$' && low[0] != L'.' && !skip.count(low)) next.emplace_back(folder / name, level + 1);
                    continue;
                }
                const bool image = low.size() > 4 && (low.ends_with(L".iso") || low.ends_with(L".chd") || low.ends_with(L".bin"));
                const std::uint64_t size = (static_cast<std::uint64_t>(entry.nFileSizeHigh) << 32) | entry.nFileSizeLow;
                if (!image || size < 300ull << 20 || !told.insert(lower((folder / name).wstring())).second) continue;
                if (low.find(L"dynasty") != low.npos || low.find(L"warriors") != low.npos || low.find(L"dw3") != low.npos || low.find(L"dw2") != low.npos || low.find(L"slus") != low.npos) found(folder / name);
                else others.push_back(folder / name);
            } while (!stop && FindNextFileW(list, &entry));
            FindClose(list);
        }
    };

    walk(beside, 1);
    if (beside.has_parent_path() && beside.parent_path() != beside.root_path()) walk(beside.parent_path(), 1);
    for (const KNOWNFOLDERID &id : {FOLDERID_Downloads, FOLDERID_Desktop, FOLDERID_Documents, FOLDERID_Games}) {
        PWSTR text = nullptr;
        if (SUCCEEDED(SHGetKnownFolderPath(id, KF_FLAG_DONT_VERIFY, nullptr, &text)) && text) walk(text, 3);
        CoTaskMemFree(text);
    }
    wchar_t drives[256] = {};
    GetLogicalDriveStringsW(255, drives);
    for (const wchar_t *drive = drives; *drive; drive += std::wcslen(drive) + 1)
        if (const UINT type = GetDriveTypeW(drive); type == DRIVE_FIXED || type == DRIVE_REMOVABLE) walk(drive, 3);
    for (const fs::path &path : others) {
        if (stop || clock::now() > until) return;
        found(path);
    }
}

}
