import { useState, useEffect, useCallback } from 'react'
import { Mic, MicOff } from 'lucide-react'

// Define the SpeechRecognition types since they're not in the standard TS DOM lib
declare global {
  interface Window {
    SpeechRecognition: any;
    webkitSpeechRecognition: any;
  }
}

export function VoiceAssistant() {
  const [isListening, setIsListening] = useState(false)
  const [transcript, setTranscript] = useState('')
  const [recognition, setRecognition] = useState<any>(null)
  
  useEffect(() => {
    // Initialize Speech Recognition
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (SpeechRecognition) {
      const rec = new SpeechRecognition()
      rec.continuous = true
      rec.interimResults = true
      
      rec.onresult = (event: any) => {
        let currentTranscript = ''
        for (let i = event.resultIndex; i < event.results.length; i++) {
          if (event.results[i].isFinal) {
             currentTranscript += event.results[i][0].transcript + ' '
             
             // Attempt to auto-fill search bars or active elements if applicable
             const activeElement = document.activeElement as HTMLInputElement
             if (activeElement && (activeElement.tagName === 'INPUT' || activeElement.tagName === 'TEXTAREA')) {
                 activeElement.value = event.results[i][0].transcript
                 // Dispatch an input event so React state updates
                 activeElement.dispatchEvent(new Event('input', { bubbles: true }))
             }
          }
        }
        setTranscript(currentTranscript)
      }

      rec.onerror = (event: any) => {
        console.error("Speech recognition error", event.error)
        setIsListening(false)
      }

      rec.onend = () => {
        setIsListening(false)
      }

      setRecognition(rec)
    }
  }, [])

  const toggleListening = useCallback(() => {
    if (isListening) {
      recognition?.stop()
      setIsListening(false)
    } else {
      setTranscript('')
      recognition?.start()
      setIsListening(true)
    }
  }, [isListening, recognition])

  if (!recognition) {
     return null // Browser doesn't support Web Speech API
  }

  return (
    <div className="flex items-center gap-2">
       {isListening && (
           <span className="text-xs text-blue-400 bg-blue-900/30 px-2 py-1 rounded animate-pulse truncate max-w-[120px]">
             {transcript || 'Listening...'}
           </span>
       )}
      <button 
        onClick={toggleListening}
        className={`p-2 rounded-full transition-colors ${isListening ? 'bg-red-500 text-white animate-pulse' : 'bg-gray-800 text-gray-400 hover:text-white'}`}
        title="Voice Assistant (Type into active text box)"
      >
        {isListening ? <Mic size={20} /> : <MicOff size={20} />}
      </button>
    </div>
  )
}
