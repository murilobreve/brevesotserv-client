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
// client goes there, and there is no OpenGL at all. A macro's own name inside it is
// not replaced again: that one is the real function.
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
#else
#define GL_POINTER(name) gl##name
#endif

#define glBindTexture(...) (SoftGL::on ? SoftGL::bindTexture(__VA_ARGS__) : glBindTexture(__VA_ARGS__))
#define glBlendFunc(...) (SoftGL::on ? SoftGL::blendFunc(__VA_ARGS__) : glBlendFunc(__VA_ARGS__))
#define glClear(...) (SoftGL::on ? SoftGL::clear(__VA_ARGS__) : glClear(__VA_ARGS__))
#define glClearColor(...) (SoftGL::on ? SoftGL::clearColor(__VA_ARGS__) : glClearColor(__VA_ARGS__))
#define glColorMask(...) (SoftGL::on ? SoftGL::colorMask(__VA_ARGS__) : glColorMask(__VA_ARGS__))
#define glDeleteTextures(...) (SoftGL::on ? SoftGL::deleteTextures(__VA_ARGS__) : glDeleteTextures(__VA_ARGS__))
#define glDisable(...) (SoftGL::on ? SoftGL::disable(__VA_ARGS__) : glDisable(__VA_ARGS__))
#define glDrawArrays(...) (SoftGL::on ? SoftGL::drawArrays(__VA_ARGS__) : glDrawArrays(__VA_ARGS__))
#define glEnable(...) (SoftGL::on ? SoftGL::enable(__VA_ARGS__) : glEnable(__VA_ARGS__))
#define glGenTextures(...) (SoftGL::on ? SoftGL::genTextures(__VA_ARGS__) : glGenTextures(__VA_ARGS__))
#define glGetIntegerv(...) (SoftGL::on ? SoftGL::getIntegerv(__VA_ARGS__) : glGetIntegerv(__VA_ARGS__))
#define glGetString(...) (SoftGL::on ? SoftGL::getString(__VA_ARGS__) : glGetString(__VA_ARGS__))
#define glLineWidth(...) (SoftGL::on ? SoftGL::lineWidth(__VA_ARGS__) : glLineWidth(__VA_ARGS__))
#define glReadPixels(...) (SoftGL::on ? SoftGL::readPixels(__VA_ARGS__) : glReadPixels(__VA_ARGS__))
#define glScissor(...) (SoftGL::on ? SoftGL::scissor(__VA_ARGS__) : glScissor(__VA_ARGS__))
#define glTexImage2D(...) (SoftGL::on ? SoftGL::texImage2D(__VA_ARGS__) : glTexImage2D(__VA_ARGS__))
#define glTexParameteri(...) (SoftGL::on ? SoftGL::texParameteri(__VA_ARGS__) : glTexParameteri(__VA_ARGS__))
#define glViewport(...) (SoftGL::on ? SoftGL::viewport(__VA_ARGS__) : glViewport(__VA_ARGS__))

#define glActiveTexture(...) (SoftGL::on ? SoftGL::activeTexture(__VA_ARGS__) : GL_POINTER(ActiveTexture)(__VA_ARGS__))
#define glAttachShader(...) (SoftGL::on ? SoftGL::attachShader(__VA_ARGS__) : GL_POINTER(AttachShader)(__VA_ARGS__))
#define glBindAttribLocation(...) (SoftGL::on ? SoftGL::bindAttribLocation(__VA_ARGS__) : GL_POINTER(BindAttribLocation)(__VA_ARGS__))
#define glBindFramebuffer(...) (SoftGL::on ? SoftGL::bindFramebuffer(__VA_ARGS__) : GL_POINTER(BindFramebuffer)(__VA_ARGS__))
#define glBlendEquation(...) (SoftGL::on ? SoftGL::blendEquation(__VA_ARGS__) : GL_POINTER(BlendEquation)(__VA_ARGS__))
#define glBlendFuncSeparate(...) (SoftGL::on ? SoftGL::blendFuncSeparate(__VA_ARGS__) : GL_POINTER(BlendFuncSeparate)(__VA_ARGS__))
#define glCheckFramebufferStatus(...) (SoftGL::on ? SoftGL::checkFramebufferStatus(__VA_ARGS__) : GL_POINTER(CheckFramebufferStatus)(__VA_ARGS__))
#define glCompileShader(...) (SoftGL::on ? SoftGL::compileShader(__VA_ARGS__) : GL_POINTER(CompileShader)(__VA_ARGS__))
#define glCreateProgram(...) (SoftGL::on ? SoftGL::createProgram(__VA_ARGS__) : GL_POINTER(CreateProgram)(__VA_ARGS__))
#define glCreateShader(...) (SoftGL::on ? SoftGL::createShader(__VA_ARGS__) : GL_POINTER(CreateShader)(__VA_ARGS__))
#define glDeleteFramebuffers(...) (SoftGL::on ? SoftGL::deleteFramebuffers(__VA_ARGS__) : GL_POINTER(DeleteFramebuffers)(__VA_ARGS__))
#define glDeleteProgram(...) (SoftGL::on ? SoftGL::deleteProgram(__VA_ARGS__) : GL_POINTER(DeleteProgram)(__VA_ARGS__))
#define glDeleteShader(...) (SoftGL::on ? SoftGL::deleteShader(__VA_ARGS__) : GL_POINTER(DeleteShader)(__VA_ARGS__))
#define glDetachShader(...) (SoftGL::on ? SoftGL::detachShader(__VA_ARGS__) : GL_POINTER(DetachShader)(__VA_ARGS__))
#define glDisableVertexAttribArray(...) (SoftGL::on ? SoftGL::disableVertexAttribArray(__VA_ARGS__) : GL_POINTER(DisableVertexAttribArray)(__VA_ARGS__))
#define glEnableVertexAttribArray(...) (SoftGL::on ? SoftGL::enableVertexAttribArray(__VA_ARGS__) : GL_POINTER(EnableVertexAttribArray)(__VA_ARGS__))
#define glFramebufferTexture2D(...) (SoftGL::on ? SoftGL::framebufferTexture2D(__VA_ARGS__) : GL_POINTER(FramebufferTexture2D)(__VA_ARGS__))
#define glGenFramebuffers(...) (SoftGL::on ? SoftGL::genFramebuffers(__VA_ARGS__) : GL_POINTER(GenFramebuffers)(__VA_ARGS__))
#define glGenerateMipmap(...) (SoftGL::on ? SoftGL::generateMipmap(__VA_ARGS__) : GL_POINTER(GenerateMipmap)(__VA_ARGS__))
#define glGetAttribLocation(...) (SoftGL::on ? SoftGL::getAttribLocation(__VA_ARGS__) : GL_POINTER(GetAttribLocation)(__VA_ARGS__))
#define glGetProgramInfoLog(...) (SoftGL::on ? SoftGL::getProgramInfoLog(__VA_ARGS__) : GL_POINTER(GetProgramInfoLog)(__VA_ARGS__))
#define glGetProgramiv(...) (SoftGL::on ? SoftGL::getProgramiv(__VA_ARGS__) : GL_POINTER(GetProgramiv)(__VA_ARGS__))
#define glGetShaderInfoLog(...) (SoftGL::on ? SoftGL::getShaderInfoLog(__VA_ARGS__) : GL_POINTER(GetShaderInfoLog)(__VA_ARGS__))
#define glGetShaderiv(...) (SoftGL::on ? SoftGL::getShaderiv(__VA_ARGS__) : GL_POINTER(GetShaderiv)(__VA_ARGS__))
#define glGetUniformLocation(...) (SoftGL::on ? SoftGL::getUniformLocation(__VA_ARGS__) : GL_POINTER(GetUniformLocation)(__VA_ARGS__))
#define glLinkProgram(...) (SoftGL::on ? SoftGL::linkProgram(__VA_ARGS__) : GL_POINTER(LinkProgram)(__VA_ARGS__))
#define glShaderSource(...) (SoftGL::on ? SoftGL::shaderSource(__VA_ARGS__) : GL_POINTER(ShaderSource)(__VA_ARGS__))
#define glUniform1f(...) (SoftGL::on ? SoftGL::uniform1f(__VA_ARGS__) : GL_POINTER(Uniform1f)(__VA_ARGS__))
#define glUniform1i(...) (SoftGL::on ? SoftGL::uniform1i(__VA_ARGS__) : GL_POINTER(Uniform1i)(__VA_ARGS__))
#define glUniform2f(...) (SoftGL::on ? SoftGL::uniform2f(__VA_ARGS__) : GL_POINTER(Uniform2f)(__VA_ARGS__))
#define glUniform3f(...) (SoftGL::on ? SoftGL::uniform3f(__VA_ARGS__) : GL_POINTER(Uniform3f)(__VA_ARGS__))
#define glUniform4f(...) (SoftGL::on ? SoftGL::uniform4f(__VA_ARGS__) : GL_POINTER(Uniform4f)(__VA_ARGS__))
#define glUniformMatrix2fv(...) (SoftGL::on ? SoftGL::uniformMatrix2fv(__VA_ARGS__) : GL_POINTER(UniformMatrix2fv)(__VA_ARGS__))
#define glUniformMatrix3fv(...) (SoftGL::on ? SoftGL::uniformMatrix3fv(__VA_ARGS__) : GL_POINTER(UniformMatrix3fv)(__VA_ARGS__))
#define glUseProgram(...) (SoftGL::on ? SoftGL::useProgram(__VA_ARGS__) : GL_POINTER(UseProgram)(__VA_ARGS__))
#define glVertexAttrib1f(...) (SoftGL::on ? SoftGL::vertexAttrib1f(__VA_ARGS__) : GL_POINTER(VertexAttrib1f)(__VA_ARGS__))
#define glVertexAttrib2f(...) (SoftGL::on ? SoftGL::vertexAttrib2f(__VA_ARGS__) : GL_POINTER(VertexAttrib2f)(__VA_ARGS__))
#define glVertexAttrib3f(...) (SoftGL::on ? SoftGL::vertexAttrib3f(__VA_ARGS__) : GL_POINTER(VertexAttrib3f)(__VA_ARGS__))
#define glVertexAttribPointer(...) (SoftGL::on ? SoftGL::vertexAttribPointer(__VA_ARGS__) : GL_POINTER(VertexAttribPointer)(__VA_ARGS__))
