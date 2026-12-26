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

#if defined(OPENGL_ES) || defined(__EMSCRIPTEN__) || defined(__ANDROID__)
 // for static linking
#define GL_APICALL
#define EGLAPI
#include <GLES3/gl3.h>
#elif defined(__APPLE__)
#define GLEW_STATIC
#define GLEW_NO_GLU
#include <GL/glew.h>
#else
#ifndef _MSC_VER
#define GLEW_STATIC
#endif
#include <GL/glew.h>
#endif

#include "softgl.h"

// The light mode (softgl.h) draws in OpenGL's place: with it on, every call of the
// client goes there, and there is no OpenGL at all. Below, the name of each function
// the client calls becomes the one here that asks which of the two it is.
namespace SoftOrCard
{
#define SOFT_OR_CARD(soft, card) \
    template<class... Args> \
    auto soft(Args... args) { return SoftGL::on ? SoftGL::soft(args...) : card(args...); }

    SOFT_OR_CARD(activeTexture, glActiveTexture)
    SOFT_OR_CARD(attachShader, glAttachShader)
    SOFT_OR_CARD(bindAttribLocation, glBindAttribLocation)
    SOFT_OR_CARD(bindFramebuffer, glBindFramebuffer)
    SOFT_OR_CARD(bindTexture, glBindTexture)
    SOFT_OR_CARD(blendEquation, glBlendEquation)
    SOFT_OR_CARD(blendFunc, glBlendFunc)
    SOFT_OR_CARD(blendFuncSeparate, glBlendFuncSeparate)
    SOFT_OR_CARD(checkFramebufferStatus, glCheckFramebufferStatus)
    SOFT_OR_CARD(clear, glClear)
    SOFT_OR_CARD(clearColor, glClearColor)
    SOFT_OR_CARD(colorMask, glColorMask)
    SOFT_OR_CARD(compileShader, glCompileShader)
    SOFT_OR_CARD(createProgram, glCreateProgram)
    SOFT_OR_CARD(createShader, glCreateShader)
    SOFT_OR_CARD(deleteFramebuffers, glDeleteFramebuffers)
    SOFT_OR_CARD(deleteProgram, glDeleteProgram)
    SOFT_OR_CARD(deleteShader, glDeleteShader)
    SOFT_OR_CARD(deleteTextures, glDeleteTextures)
    SOFT_OR_CARD(detachShader, glDetachShader)
    SOFT_OR_CARD(disable, glDisable)
    SOFT_OR_CARD(disableVertexAttribArray, glDisableVertexAttribArray)
    SOFT_OR_CARD(drawArrays, glDrawArrays)
    SOFT_OR_CARD(enable, glEnable)
    SOFT_OR_CARD(enableVertexAttribArray, glEnableVertexAttribArray)
    SOFT_OR_CARD(framebufferTexture2D, glFramebufferTexture2D)
    SOFT_OR_CARD(genFramebuffers, glGenFramebuffers)
    SOFT_OR_CARD(genTextures, glGenTextures)
    SOFT_OR_CARD(generateMipmap, glGenerateMipmap)
    SOFT_OR_CARD(getAttribLocation, glGetAttribLocation)
    SOFT_OR_CARD(getIntegerv, glGetIntegerv)
    SOFT_OR_CARD(getProgramInfoLog, glGetProgramInfoLog)
    SOFT_OR_CARD(getProgramiv, glGetProgramiv)
    SOFT_OR_CARD(getShaderInfoLog, glGetShaderInfoLog)
    SOFT_OR_CARD(getShaderiv, glGetShaderiv)
    SOFT_OR_CARD(getString, glGetString)
    SOFT_OR_CARD(getUniformLocation, glGetUniformLocation)
    SOFT_OR_CARD(lineWidth, glLineWidth)
    SOFT_OR_CARD(linkProgram, glLinkProgram)
    SOFT_OR_CARD(readPixels, glReadPixels)
    SOFT_OR_CARD(scissor, glScissor)
    SOFT_OR_CARD(shaderSource, glShaderSource)
    SOFT_OR_CARD(texImage2D, glTexImage2D)
    SOFT_OR_CARD(texParameteri, glTexParameteri)
    SOFT_OR_CARD(uniform1f, glUniform1f)
    SOFT_OR_CARD(uniform1i, glUniform1i)
    SOFT_OR_CARD(uniform2f, glUniform2f)
    SOFT_OR_CARD(uniform3f, glUniform3f)
    SOFT_OR_CARD(uniform4f, glUniform4f)
    SOFT_OR_CARD(uniformMatrix2fv, glUniformMatrix2fv)
    SOFT_OR_CARD(uniformMatrix3fv, glUniformMatrix3fv)
    SOFT_OR_CARD(useProgram, glUseProgram)
    SOFT_OR_CARD(vertexAttrib1f, glVertexAttrib1f)
    SOFT_OR_CARD(vertexAttrib2f, glVertexAttrib2f)
    SOFT_OR_CARD(vertexAttrib3f, glVertexAttrib3f)
    SOFT_OR_CARD(vertexAttribPointer, glVertexAttribPointer)
    SOFT_OR_CARD(viewport, glViewport)

#undef SOFT_OR_CARD
}

#ifdef __glew_h__
// (these are pointers of GLEW's, and names of its macros)
#define GL_POINTER(name) GLEW_GET_FUN(__glew##name)
#undef glActiveTexture
#undef glAttachShader
#undef glBindAttribLocation
#undef glBindFramebuffer
#undef glBlendEquation
#undef glBlendFuncSeparate
#undef glCheckFramebufferStatus
#undef glCompileShader
#undef glCreateProgram
#undef glCreateShader
#undef glDeleteFramebuffers
#undef glDeleteProgram
#undef glDeleteShader
#undef glDetachShader
#undef glDisableVertexAttribArray
#undef glEnableVertexAttribArray
#undef glFramebufferTexture2D
#undef glGenFramebuffers
#undef glGenerateMipmap
#undef glGetAttribLocation
#undef glGetProgramInfoLog
#undef glGetProgramiv
#undef glGetShaderInfoLog
#undef glGetShaderiv
#undef glGetUniformLocation
#undef glLinkProgram
#undef glShaderSource
#undef glUniform1f
#undef glUniform1i
#undef glUniform2f
#undef glUniform3f
#undef glUniform4f
#undef glUniformMatrix2fv
#undef glUniformMatrix3fv
#undef glUseProgram
#undef glVertexAttrib1f
#undef glVertexAttrib2f
#undef glVertexAttrib3f
#undef glVertexAttribPointer
#endif

#define glActiveTexture SoftOrCard::activeTexture
#define glAttachShader SoftOrCard::attachShader
#define glBindAttribLocation SoftOrCard::bindAttribLocation
#define glBindFramebuffer SoftOrCard::bindFramebuffer
#define glBindTexture SoftOrCard::bindTexture
#define glBlendEquation SoftOrCard::blendEquation
#define glBlendFunc SoftOrCard::blendFunc
#define glBlendFuncSeparate SoftOrCard::blendFuncSeparate
#define glCheckFramebufferStatus SoftOrCard::checkFramebufferStatus
#define glClear SoftOrCard::clear
#define glClearColor SoftOrCard::clearColor
#define glColorMask SoftOrCard::colorMask
#define glCompileShader SoftOrCard::compileShader
#define glCreateProgram SoftOrCard::createProgram
#define glCreateShader SoftOrCard::createShader
#define glDeleteFramebuffers SoftOrCard::deleteFramebuffers
#define glDeleteProgram SoftOrCard::deleteProgram
#define glDeleteShader SoftOrCard::deleteShader
#define glDeleteTextures SoftOrCard::deleteTextures
#define glDetachShader SoftOrCard::detachShader
#define glDisable SoftOrCard::disable
#define glDisableVertexAttribArray SoftOrCard::disableVertexAttribArray
#define glDrawArrays SoftOrCard::drawArrays
#define glEnable SoftOrCard::enable
#define glEnableVertexAttribArray SoftOrCard::enableVertexAttribArray
#define glFramebufferTexture2D SoftOrCard::framebufferTexture2D
#define glGenFramebuffers SoftOrCard::genFramebuffers
#define glGenTextures SoftOrCard::genTextures
#define glGenerateMipmap SoftOrCard::generateMipmap
#define glGetAttribLocation SoftOrCard::getAttribLocation
#define glGetIntegerv SoftOrCard::getIntegerv
#define glGetProgramInfoLog SoftOrCard::getProgramInfoLog
#define glGetProgramiv SoftOrCard::getProgramiv
#define glGetShaderInfoLog SoftOrCard::getShaderInfoLog
#define glGetShaderiv SoftOrCard::getShaderiv
#define glGetString SoftOrCard::getString
#define glGetUniformLocation SoftOrCard::getUniformLocation
#define glLineWidth SoftOrCard::lineWidth
#define glLinkProgram SoftOrCard::linkProgram
#define glReadPixels SoftOrCard::readPixels
#define glScissor SoftOrCard::scissor
#define glShaderSource SoftOrCard::shaderSource
#define glTexImage2D SoftOrCard::texImage2D
#define glTexParameteri SoftOrCard::texParameteri
#define glUniform1f SoftOrCard::uniform1f
#define glUniform1i SoftOrCard::uniform1i
#define glUniform2f SoftOrCard::uniform2f
#define glUniform3f SoftOrCard::uniform3f
#define glUniform4f SoftOrCard::uniform4f
#define glUniformMatrix2fv SoftOrCard::uniformMatrix2fv
#define glUniformMatrix3fv SoftOrCard::uniformMatrix3fv
#define glUseProgram SoftOrCard::useProgram
#define glVertexAttrib1f SoftOrCard::vertexAttrib1f
#define glVertexAttrib2f SoftOrCard::vertexAttrib2f
#define glVertexAttrib3f SoftOrCard::vertexAttrib3f
#define glVertexAttribPointer SoftOrCard::vertexAttribPointer
#define glViewport SoftOrCard::viewport
