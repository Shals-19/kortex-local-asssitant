import { useState, useEffect, useCallback, useRef } from 'react'
import { Mic, MicOff, Send } from 'lucide-react'
import { api } from '../api/client'

// Define the SpeechRecognition types since they're not in the standard TS DOM lib
declare global {
  interface Window {
    SpeechRecognition: any;
    webkitSpeechRecognition: any;
  }
}

export function VoiceAssistant() {
  const [isListening, setIsListening] = useState(false)
  const [recognition, setRecognition] = useState<any>(null)
  const [commandText, setCommandText] = useState('')
  const [assistantMessage, setAssistantMessage] = useState<string | null>(null)
  const [approvalRequestId, setApprovalRequestId] = useState<string | null>(null)
  const [pendingCommand, setPendingCommand] = useState<string | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  // Ref to track if we should auto-send on speech end
  const autoSendRef = useRef(false)
  const commandRef = useRef('')

  // Keep commandRef in sync with commandText
  useEffect(() => {
    commandRef.current = commandText
  }, [commandText])

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (SpeechRecognition) {
      const rec = new SpeechRecognition()
      rec.continuous = false      // stop after a single phrase
      rec.interimResults = true

      rec.onresult = (event: any) => {
        let finalTranscript = ''
        let interimTranscript = ''
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i]
          if (result.isFinal) {
            finalTranscript += result[0].transcript + ' '
          } else {
            interimTranscript += result[0].transcript
          }
        }
        if (finalTranscript.trim()) {
          setCommandText((current) => `${current} ${finalTranscript.trim()}`.trim())
          autoSendRef.current = true // flag: auto-send when speech ends
        } else if (interimTranscript.trim()) {
          // Show interim text so user sees real-time feedback
          setCommandText((current) => {
            const base = current.replace(/\s*\[…\].*$/, '') // strip previous interim
            return `${base} ${interimTranscript.trim()}`.trim()
          })
        }
      }

      rec.onerror = (event: any) => {
        console.error('Speech recognition error', event.error)
        // Don't show "no-speech" as a scary error – it's common
        if (event.error !== 'no-speech') {
          setErrorMessage(`Speech recognition error: ${event.error}`)
        }
        setIsListening(false)
      }

      rec.onend = () => {
        setIsListening(false)
        // Auto-send if we captured a final transcript
        if (autoSendRef.current && commandRef.current.trim()) {
          autoSendRef.current = false
          // Small delay so state settles
          setTimeout(() => {
            _executeSend(commandRef.current.trim())
          }, 200)
        }
      }

      setRecognition(rec)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Internal send function that doesn't depend on commandText state timing
  // Uses the /api/chat endpoint which handles BOTH structured actions AND
  // natural conversation via Ollama, so the voice assistant is fully capable.
  const _executeSend = useCallback(async (command: string, _confirm = false) => {
    if (!command) return
    setIsProcessing(true)
    setErrorMessage(null)
    setAssistantMessage('Processing…')

    try {
      const response = await api.sendChatMessage(command)
      setAssistantMessage(response.content)
      setErrorMessage(null)
      setApprovalRequestId(null)
      setPendingCommand(null)
      setCommandText('')
    } catch (error: any) {
      const message = error?.message || 'Failed to process voice command.'
      setErrorMessage(message)
      setAssistantMessage(null)
    } finally {
      setIsProcessing(false)
    }
  }, [])

  const toggleListening = useCallback(() => {
    if (isListening) {
      recognition?.stop()
      setIsListening(false)
    } else {
      setErrorMessage(null)
      setAssistantMessage(null)
      setCommandText('')
      autoSendRef.current = false
      recognition?.start()
      setIsListening(true)
    }
  }, [isListening, recognition])

  const handleSendCommand = useCallback(async (confirm = false) => {
    const command = commandText.trim()
    if (!command) {
      setErrorMessage('Speak a command first or type it in.')
      return
    }
    await _executeSend(command, confirm)
  }, [commandText, _executeSend])

  const speak = useCallback((text: string) => {
    if (!window.speechSynthesis) return
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.rate = 1.0
    utterance.pitch = 1.0
    window.speechSynthesis.speak(utterance)
  }, [])

  useEffect(() => {
    if (assistantMessage && !isProcessing) {
      speak(assistantMessage)
    }
  }, [assistantMessage, isProcessing, speak])

  const handleApproveAndExecute = useCallback(async () => {
    if (!approvalRequestId || !pendingCommand) {
      return
    }
    setIsProcessing(true)
    setErrorMessage(null)
    try {
      await api.approvePermission(approvalRequestId, true)
      setApprovalRequestId(null)
      setAssistantMessage('Approval granted. Executing command now…')
      await _executeSend(pendingCommand, true)
    } catch (error: any) {
      const message = error?.data?.message || error?.message || 'Failed to approve the action.'
      setErrorMessage(message)
    } finally {
      setIsProcessing(false)
    }
  }, [approvalRequestId, pendingCommand, _executeSend])

  if (!recognition) {
    return null
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <button
          onClick={toggleListening}
          className={`p-2 rounded-full transition-colors ${isListening ? 'bg-red-500 text-white animate-pulse' : 'bg-gray-800 text-gray-400 hover:text-white'}`}
          title={isListening ? 'Stop listening' : 'Start listening'}
        >
          {isListening ? <Mic size={20} /> : <MicOff size={20} />}
        </button>
        <button
          onClick={() => window.speechSynthesis.cancel()}
          className="p-2 rounded-full bg-gray-800 text-gray-400 hover:text-white"
          title="Stop Speaking"
        >
          <span className="text-xs font-bold">Stop</span>
        </button>
        <div className="min-w-0 flex-1">
          <div className="text-xs text-gray-400">Voice Assistant</div>
        </div>
      </div>

      {/* Editable command input */}
      <div className="flex gap-2">
        <input
          type="text"
          value={commandText}
          onChange={(e) => setCommandText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !isProcessing && commandText.trim()) {
              handleSendCommand(false)
            }
          }}
          placeholder='Say or type: "create a project called MyApp"'
          className="flex-1 bg-gray-800/60 border border-gray-700/50 rounded px-3 py-1.5 text-sm text-gray-200 placeholder:text-gray-500 focus:outline-none focus:border-blue-500/50"
          disabled={isProcessing}
        />
        <button
          disabled={isProcessing || !commandText.trim()}
          onClick={() => handleSendCommand(false)}
          className="p-2 rounded bg-green-600 text-white hover:bg-green-500 disabled:opacity-50 transition-colors"
          title="Send command"
        >
          <Send size={16} />
        </button>
      </div>

      <div className="space-y-1 text-xs">
        {assistantMessage && <div className="text-green-300">{assistantMessage}</div>}
        {errorMessage && <div className="text-red-400">{errorMessage}</div>}
        {approvalRequestId && (
          <div className="space-y-1">
            <div className="text-yellow-300">Approval required to execute this command.</div>
            <button
              disabled={isProcessing}
              onClick={handleApproveAndExecute}
              className="w-full rounded bg-blue-600 px-2 py-1 text-xs text-white hover:bg-blue-500 disabled:opacity-50"
            >
              Approve and execute
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
