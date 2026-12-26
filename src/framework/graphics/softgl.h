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

#pragma once

// The light mode: the client draws by itself, without OpenGL.
//
// On a computer whose video card is of no use to it (an old one, a virtual
// machine, a browser with the card blocked) OpenGL is imitated by the processor,
// by programs made for anything three-dimensional: a picture of this game took
// them a tenth of a second and more, on two cores. All the game asks of OpenGL is
// small pictures laid over each other, and that is copying memory.
//
// So these are the few OpenGL functions the client calls (all of them, as it
// calls them: arrays of its own, triangles that are nearly always the two of an
// upright rectangle, the painter's four programs), over plain memory. glutil.h
// sends every gl call here while `on`. With it off, which is on any computer
// with a video card, nothing of this runs.
//
// A shader of the modules is not run: its picture is drawn plain, or through the
// colours its source gives for that in a comment (see `softColors` in the .cpp).

#include <cstddef>
#include <cstdint>

namespace SoftGL
{
    // Decided once, before the window is made; only read from there on.
    extern bool on;

    // The picture of the window: 4 bytes to a pixel (R, G, B, and A, which is always
    // 255), the first line is the lowest one, as in OpenGL. Null until resize().
    void resize(int width, int height);
    const uint32_t* picture();
    int width();
    int height();
    // was anything drawn in the window's picture since the last time this was asked?
    bool takeTouched();

    // bytes held by the pictures
    std::size_t memory();

    void activeTexture(uint32_t unit);
    void attachShader(uint32_t program, uint32_t shader);
    void bindAttribLocation(uint32_t program, uint32_t index, const char* name);
    void bindFramebuffer(uint32_t target, uint32_t id);
    void bindTexture(uint32_t target, uint32_t id);
    void blendEquation(uint32_t mode);
    void blendFunc(uint32_t src, uint32_t dst);
    void blendFuncSeparate(uint32_t srcColor, uint32_t dstColor, uint32_t srcAlpha, uint32_t dstAlpha);
    uint32_t checkFramebufferStatus(uint32_t target);
    void clear(uint32_t mask);
    void clearColor(float r, float g, float b, float a);
    void colorMask(uint8_t r, uint8_t g, uint8_t b, uint8_t a);
    void compileShader(uint32_t shader);
    uint32_t createProgram();
    uint32_t createShader(uint32_t type);
    void deleteFramebuffers(int count, const uint32_t* ids);
    void deleteProgram(uint32_t program);
    void deleteShader(uint32_t shader);
    void deleteTextures(int count, const uint32_t* ids);
    void detachShader(uint32_t program, uint32_t shader);
    void disable(uint32_t what);
    void disableVertexAttribArray(uint32_t index);
    void drawArrays(uint32_t mode, int first, int count);
    void enable(uint32_t what);
    void enableVertexAttribArray(uint32_t index);
    void framebufferTexture2D(uint32_t target, uint32_t attachment, uint32_t textarget, uint32_t texture, int level);
    void genFramebuffers(int count, uint32_t* ids);
    void genTextures(int count, uint32_t* ids);
    void generateMipmap(uint32_t target);
    int getAttribLocation(uint32_t program, const char* name);
    void getIntegerv(uint32_t what, int* value);
    void getProgramInfoLog(uint32_t program, int size, int* length, char* text);
    void getProgramiv(uint32_t program, uint32_t what, int* value);
    void getShaderInfoLog(uint32_t shader, int size, int* length, char* text);
    void getShaderiv(uint32_t shader, uint32_t what, int* value);
    const uint8_t* getString(uint32_t what);
    int getUniformLocation(uint32_t program, const char* name);
    void lineWidth(float width);
    void linkProgram(uint32_t program);
    void readPixels(int x, int y, int width, int height, uint32_t format, uint32_t type, void* pixels);
    void scissor(int x, int y, int width, int height);
    void shaderSource(uint32_t shader, int count, const char* const* text, const int* length);
    void texImage2D(uint32_t target, int level, int internalFormat, int width, int height, int border, uint32_t format, uint32_t type, const void* pixels);
    void texParameteri(uint32_t target, uint32_t what, int value);
    void uniform1f(int location, float x);
    void uniform1i(int location, int x);
    void uniform2f(int location, float x, float y);
    void uniform3f(int location, float x, float y, float z);
    void uniform4f(int location, float x, float y, float z, float w);
    void uniformMatrix2fv(int location, int count, uint8_t transpose, const float* values);
    void uniformMatrix3fv(int location, int count, uint8_t transpose, const float* values);
    void useProgram(uint32_t program);
    void vertexAttrib1f(uint32_t index, float x);
    void vertexAttrib2f(uint32_t index, float x, float y);
    void vertexAttrib3f(uint32_t index, float x, float y, float z);
    void vertexAttribPointer(uint32_t index, int size, uint32_t type, uint8_t normalized, int stride, const void* values);
    void viewport(int x, int y, int width, int height);
}
