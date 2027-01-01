/*
 * Copyright (c) 2010-2026 OTClient <https://github.com/edubart/otclient>
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

#include "shadermanager.h"

#include <mutex>

#include "paintershaderprogram.h"
#include "shader.h"
#include "framework/core/eventdispatcher.h"
#include "framework/core/resourcemanager.h"
#include "shader/shadersources.h"

ShaderManager g_shaders;

namespace
{
[[nodiscard]] std::string joinManagerShaderSources(const std::string_view first, const std::string_view second)
{
    std::string source;
    source.reserve(first.size() + second.size());
    source.append(first.data(), first.size());
    source.append(second.data(), second.size());
    return source;
}
}

// The events below run later on the main dispatcher: they keep their own
// copy of the name and code (a view into a Lua string can be gone by then,
// which gave shaders garbage names in the browser build).
void ShaderManager::init() { PainterShaderProgram::release(); }
void ShaderManager::terminate()
{
    clear();
    m_retired.clear();
}

// Called when the modules load again (another language chosen: the first thing a
// new player does). What was queued to be drawn names its shader by a bare pointer
// (DrawPool), and a part of the screen that nothing repaints stays queued for long:
// a shader freed here was still used seconds later (crash of 2027-01-01, in
// bindMultiTextures). So they are only put away, and freed when the game closes.
void ShaderManager::clear() {
    std::unique_lock lock(m_mutex);
    m_making.clear();
    m_retired.insert(m_retired.end(), m_shadersVector.begin(), m_shadersVector.end());
    m_shaders.clear();
    m_shadersVector.clear();
}

void ShaderManager::putShader(std::string name, const PainterShaderProgramPtr& shader) {
    std::unique_lock lock(m_mutex);
    if (m_shaders.try_emplace(std::move(name), shader).second) {
        m_shadersVector.emplace_back(shader);
        shader->m_id = m_shadersVector.size();
    }
}

void ShaderManager::createShader(const std::string_view name, bool useFramebuffer)
{
    g_mainDispatcher.addEvent([this, name = std::string(name), useFramebuffer] {
        const auto& shader = std::make_shared<PainterShaderProgram>();
        shader->setUseFramebuffer(useFramebuffer);
        putShader(name, shader);
        return shader;
    });
}

void ShaderManager::createFragmentShader(const std::string_view name, const std::string_view file, bool useFramebuffer)
{
    const auto& filePath = g_resources.resolvePath(file.data());
    g_mainDispatcher.addEvent([this, name = std::string(name), filePath, useFramebuffer] {
        const auto& shader = std::make_shared<PainterShaderProgram>();
        shader->setUseFramebuffer(useFramebuffer);
        if (!shader)
            return;

        const auto& path = g_resources.guessFilePath(filePath, "frag");

        shader->addShaderFromSourceCode(ShaderType::VERTEX, joinManagerShaderSources(glslMainWithTexCoordsVertexShader, glslPositionOnlyVertexShader));
        if (!shader->addShaderFromSourceFile(ShaderType::FRAGMENT, path)) {
            g_logger.error("Unable to load fragment shader '{}' from source file '{}'", name, path);
            return;
        }

        if (!shader->link()) {
            g_logger.error("Unable to link shader '{}' from file '{}'", name, path);
            return;
        }

        putShader(name, shader);
    });
}

void ShaderManager::createFragmentShaderFromCode(const std::string_view name, const std::string_view code, bool useFramebuffer)
{
    makeFromCode(name, code, useFramebuffer, false);
}

void ShaderManager::createFragmentShaderAside(const std::string_view name, const std::string_view code)
{
    makeFromCode(name, code, false, true);
}

void ShaderManager::makeFromCode(const std::string_view name, const std::string_view code, const bool useFramebuffer, const bool mayWait)
{
    g_mainDispatcher.addEvent([this, name = std::string(name), code = std::string(code), useFramebuffer, mayWait] {
        const auto& shader = std::make_shared<PainterShaderProgram>();
        shader->setUseFramebuffer(useFramebuffer);
        if (!shader)
            return;

        // A large one takes the driver from a tenth of a second to a few (Direct3D
        // most of all), and the whole game stood still meanwhile: in the temple,
        // right after entering. Where the driver can do it aside, the game goes on.
        // Only for who asked for that and looks for the shader until it is there: the
        // others count on each being there after the ones asked for before it (the
        // materials of the paper dolls were given up as failed, 2026-12-26).
        const bool aside = mayWait && ShaderProgram::canLinkAside() && !m_making.contains(name);

        shader->addShaderFromSourceCode(ShaderType::VERTEX, joinManagerShaderSources(glslMainWithTexCoordsVertexShader, glslPositionOnlyVertexShader), !aside);
        if (!shader->addShaderFromSourceCode(ShaderType::FRAGMENT, code, !aside)) {
            g_logger.error("Unable to load fragment shader '{}'", name);
            return;
        }

        if (aside) {
            shader->beginLink();
            m_making.try_emplace(name);
            finishShader(name, shader, MAKING_LOOKS);
            return;
        }

        if (!shader->link()) {
            g_logger.error("Unable to link shader '{}'", name);
            return;
        }

        putShader(name, shader);
    });
}

// `looks`: how many times more the driver is asked before it is waited for
void ShaderManager::finishShader(const std::string& name, const PainterShaderProgramPtr& shader, const int looks)
{
    if (looks > 0 && !shader->isLinkDone()) {
        g_mainDispatcher.scheduleEvent([this, name, shader, looks] { finishShader(name, shader, looks - 1); }, MAKING_INTERVAL);
        return;
    }

    if (shader->link()) {
        putShader(name, shader);
    } else {
        for (const auto& part : shader->getShaders())
            g_logger.error("Unable to make shader '{}': {}", name, part->log());
    }

    // what was asked of it meanwhile
    const auto it = m_making.find(name);
    if (it == m_making.end())
        return;
    const auto waiting = std::move(it->second);
    m_making.erase(it);
    for (const auto& action : waiting)
        action();
}

void ShaderManager::whenMade(const std::string_view name, const std::function<void()>& action)
{
    g_mainDispatcher.addEvent([this, name = std::string(name), action] {
        if (const auto it = m_making.find(name); it != m_making.end())
            it->second.emplace_back(action);
        else
            action();
    });
}

void ShaderManager::setupItemShader(const std::string_view name)
{
    whenMade(name, [this, name = std::string(name)] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->bindUniformLocation(ITEM_ID_UNIFORM, "u_ItemId");
    });
}

void ShaderManager::setupOutfitShader(const std::string_view name)
{
    whenMade(name, [this, name = std::string(name)] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->bindUniformLocation(OUTFIT_ID_UNIFORM, "u_OutfitId");
    });
}

void ShaderManager::setupMountShader(const std::string_view name)
{
    whenMade(name, [this, name = std::string(name)] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->bindUniformLocation(MOUNT_ID_UNIFORM, "u_MountId");
    });
}

void ShaderManager::setupMapShader(const std::string_view name)
{
    whenMade(name, [this, name = std::string(name)] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->bindUniformLocation(MAP_CENTER_COORD, "u_MapCenterCoord");
        shader->bindUniformLocation(MAP_GLOBAL_COORD, "u_MapGlobalCoord");
        shader->bindUniformLocation(MAP_WALKOFFSET, "u_WalkOffset");
        shader->bindUniformLocation(MAP_ZOOM, "u_MapZoom");
    });
}

void ShaderManager::setupTextShader(const std::string_view name)
{
    whenMade(name, [this, name = std::string(name)] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->bindUniformLocation(TEXT_OFFSET_UNIFORM, "u_Offset");
        shader->bindUniformLocation(TEXT_CENTER_UNIFORM, "u_Center");
    });
}

void ShaderManager::aliasShader(const std::string_view name, const std::string_view of)
{
    whenMade(of, [this, name = std::string(name), of = std::string(of)] {
        const auto shader = getShader(of);
        if (!shader) return;
        std::unique_lock lock(m_mutex);
        m_shaders.try_emplace(name, shader);
    });
}

void ShaderManager::addMultiTexture(const std::string_view name, const std::string_view file)
{
    const auto& filePath = g_resources.resolvePath(file.data());
    whenMade(name, [this, name = std::string(name), filePath] {
        const auto& shader = getShader(name);
        if (!shader) return;
        shader->addMultiTexture(filePath);
    });
}

PainterShaderProgramPtr ShaderManager::getShader(const std::string_view name)
{
    std::shared_lock lock(m_mutex);
    const auto it = m_shaders.find(std::string(name));
    if (it != m_shaders.end())
        return it->second;

    return nullptr;
}
