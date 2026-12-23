# Mythos Voz: pastes the browser voice engine (browser/voice/mythos-voice.js)
# into a copy of the emscripten shell (browser/shell.html), in place of the
# marker <script>/*MYTHOS_VOICE*/</script> (PasteScript.cmake).
#
# Script mode, for a check without emscripten (browser/voice/test/lint.mjs):
#   cmake -DVOICE_SHELL_IN=browser/shell.html -DVOICE_JS=browser/voice/mythos-voice.js \
#         -DVOICE_SHELL_OUT=/tmp/shell.voice.html -P cmake/VoiceShell.cmake
include("${CMAKE_CURRENT_LIST_DIR}/PasteScript.cmake")

function(mythos_voice_shell shell_in voice_js shell_out)
  mythos_paste_script("${shell_in}" MYTHOS_VOICE "${voice_js}" "${shell_out}")
endfunction()

if(CMAKE_SCRIPT_MODE_FILE AND DEFINED VOICE_SHELL_OUT)
  mythos_voice_shell("${VOICE_SHELL_IN}" "${VOICE_JS}" "${VOICE_SHELL_OUT}")
endif()
