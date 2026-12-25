#pragma once

#include <filesystem>
#include <functional>
#include <string>

// The one-file download: this program with the package's zip behind it (packaging/make_single.py).
// It unpacks itself into a folder of the player's own; no administrator rights, nothing downloaded.
namespace install {

bool has_package();
// <the player's programs folder>\DW3XL with DW2 Stages TEST
std::filesystem::path usual_folder();
// Is this test version (not the main game, which has a folder like it) in the folder already?
bool is_here(const std::filesystem::path &folder);
// Unpacks into the folder, over an older version if there is one (saves and settings stay).
// Returns '' or what went wrong.
std::string unpack(const std::filesystem::path &folder, const std::function<void(double)> &progress);

}
