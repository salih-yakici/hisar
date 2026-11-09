/**
 * Pipecat protobuf çerçeveleri (SES S6, ADR-089 eki): voice-agent'taki `ProtobufFrameSerializer` ile aynı şema
 * (pipecat/frames/frames.proto, BSD-2). Kod üretmeden protobuf-ts çalışma zamanı tanımlarıyla.
 */
import { LongType, MessageType, ScalarType } from "@protobuf-ts/runtime"

interface TextFrame {
  id: number
  name: string
  text: string
}
interface AudioRawFrame {
  id: number
  name: string
  audio: Uint8Array
  sampleRate: number
  numChannels: number
  pts?: number
}
interface TranscriptionFrame {
  id: number
  name: string
  text: string
  userId: string
  timestamp: string
}
interface MessageFrame {
  data: string
}
interface InterruptionFrame {
  id: number
  name: string
}
interface Frame {
  frame:
    | { oneofKind: "text"; text: TextFrame }
    | { oneofKind: "audio"; audio: AudioRawFrame }
    | { oneofKind: "transcription"; transcription: TranscriptionFrame }
    | { oneofKind: "message"; message: MessageFrame }
    | { oneofKind: "interruption"; interruption: InterruptionFrame }
    | { oneofKind: undefined }
}

const ID = { no: 1, name: "id", kind: "scalar", T: ScalarType.UINT64, L: LongType.NUMBER } as const
const NAME = { no: 2, name: "name", kind: "scalar", T: ScalarType.STRING } as const

const TextFrameT = new MessageType<TextFrame>("pipecat.TextFrame", [
  ID,
  NAME,
  { no: 3, name: "text", kind: "scalar", T: ScalarType.STRING },
])
const AudioRawFrameT = new MessageType<AudioRawFrame>("pipecat.AudioRawFrame", [
  ID,
  NAME,
  { no: 3, name: "audio", kind: "scalar", T: ScalarType.BYTES },
  { no: 4, name: "sample_rate", kind: "scalar", T: ScalarType.UINT32 },
  { no: 5, name: "num_channels", kind: "scalar", T: ScalarType.UINT32 },
  { no: 6, name: "pts", kind: "scalar", opt: true, T: ScalarType.UINT64, L: LongType.NUMBER },
])
const TranscriptionFrameT = new MessageType<TranscriptionFrame>("pipecat.TranscriptionFrame", [
  ID,
  NAME,
  { no: 3, name: "text", kind: "scalar", T: ScalarType.STRING },
  { no: 4, name: "user_id", kind: "scalar", T: ScalarType.STRING },
  { no: 5, name: "timestamp", kind: "scalar", T: ScalarType.STRING },
])
const MessageFrameT = new MessageType<MessageFrame>("pipecat.MessageFrame", [
  { no: 1, name: "data", kind: "scalar", T: ScalarType.STRING },
])
const InterruptionFrameT = new MessageType<InterruptionFrame>("pipecat.InterruptionFrame", [ID, NAME])
const FrameT = new MessageType<Frame>("pipecat.Frame", [
  { no: 1, name: "text", kind: "message", oneof: "frame", T: () => TextFrameT },
  { no: 2, name: "audio", kind: "message", oneof: "frame", T: () => AudioRawFrameT },
  { no: 3, name: "transcription", kind: "message", oneof: "frame", T: () => TranscriptionFrameT },
  { no: 4, name: "message", kind: "message", oneof: "frame", T: () => MessageFrameT },
  { no: 5, name: "interruption", kind: "message", oneof: "frame", T: () => InterruptionFrameT },
])

/** Mikrofon parçası (16 bit PCM, tek kanal) → `audio` çerçevesi. */
export function encodeAudio(pcm: ArrayBuffer, sampleRate: number): Uint8Array {
  return FrameT.toBinary({
    frame: {
      oneofKind: "audio",
      audio: { id: 0, name: "", audio: new Uint8Array(pcm), sampleRate, numChannels: 1 },
    },
  })
}

/** RTVI iletisi (JSON) → `message` çerçevesi. */
export function encodeMessage(message: unknown): Uint8Array {
  return FrameT.toBinary({ frame: { oneofKind: "message", message: { data: JSON.stringify(message) } } })
}

export type Incoming =
  | { kind: "audio"; pcm: Uint8Array; sampleRate: number; channels: number }
  | { kind: "message"; message: unknown }
  | { kind: "interruption" }
  | { kind: "other" }

/** Sunucudan gelen çerçeve. Bozuk JSON ve bilinmeyen tür "other" olur (görüşme kesilmez). */
export function decodeFrame(data: ArrayBuffer | Uint8Array): Incoming {
  const f = FrameT.fromBinary(data instanceof Uint8Array ? data : new Uint8Array(data)).frame
  switch (f.oneofKind) {
    case "audio":
      return { kind: "audio", pcm: f.audio.audio, sampleRate: f.audio.sampleRate, channels: f.audio.numChannels || 1 }
    case "message":
      try {
        return { kind: "message", message: JSON.parse(f.message.data) }
      } catch {
        return { kind: "other" }
      }
    case "interruption":
      return { kind: "interruption" }
    default:
      return { kind: "other" }
  }
}
