// From the client root, compile this standalone test with C++17 or newer.
// Run it from the same directory so it reads the packaged client data.
#include "../../src/client/weaponcycle.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <string>

int main()
{
    std::set<unsigned> looks;
    unsigned axes = 0;
    for (const auto& file : std::filesystem::directory_iterator("data/things/custom/weapon-cycles")) {
        if (file.path().extension() != ".otpkg")
            continue;
        std::ifstream in(file.path(), std::ios::binary);
        const std::string bytes((std::istreambuf_iterator<char>(in)), {});
        assert(bytes.size() >= 128);
        const auto read32 = [&](unsigned pos) {
            uint32_t result = 0;
            for (unsigned j = 0; j < 4; ++j)
                result |= uint32_t(uint8_t(bytes[pos + j])) << (8 * j);
            return result;
        };
        for (unsigned k = 0; k < 16; ++k) {
            const auto offset = read32(k * 8), length = read32(k * 8 + 4);
            if (!length)
                continue;
            assert(offset >= 128 && offset <= bytes.size() && length <= bytes.size() - offset);
            const uint16_t look = std::stoi(file.path().stem().string()) * 16 + k;
            const auto record = std::string_view(bytes).substr(offset, length);
            WeaponCycle::Sequence seq;
            assert(seq.decode(look + 1, record).empty());
            assert(seq.decode(look, record.substr(0, 20)).empty());
            const auto png = seq.decode(look, record);
            assert(!png.empty() && seq.duration() > 0);
            const auto inserted = looks.insert(look).second;
            assert(inserted);
            axes += seq.isRevisedAxe();
            for (int pose = 0; pose < 72; ++pose) {
                const unsigned step = pose / 8, dir = pose % 4;
                const bool mount = (pose & 4) != 0;
                const auto first = seq.sample(0, step, mount, dir);
                const auto sameFrame = [&](unsigned time) {
                    const auto frame = seq.sample(time, step, mount, dir);
                    return frame.u == first.u && frame.v == first.v;
                };
                assert(first.width && first.height && sameFrame(seq.duration()));
                if (!dir && !seq.isRevisedAxe()) {
                    int area = 0;
                    for (const auto& part : WeaponCycle::Sequence::northParts(first, look, step, mount)) {
                        assert(part.u - first.u == part.x - first.x && part.v - first.v == part.y - first.y);
                        area += part.width * part.height;
                    }
                    assert(area == first.width * first.height);
                }
                if (look == 3812) { // Fire Sword
                    assert(seq.duration() == 1000 && sameFrame(499));
                    assert(!sameFrame(500) && !sameFrame(999) && sameFrame(1000));
                }
            }
        }
    }
    std::cout << looks.size() << " weapon looks, " << axes << " revised axes.\n";
    assert(looks.count(3812) && looks.size() == 678 && axes == 145);
}
