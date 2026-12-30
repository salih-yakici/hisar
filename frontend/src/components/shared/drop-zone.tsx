/** Dosya bırakma kutusu: sürüklenen dosyaları ve gizli dosya girdisinden seçilenleri aynı yere verir. İçerik ve
 * düğmeler kullananın; seçme düğmesi pencereyi `inputRef.current?.click()` ile açar. */
import { useState, type ReactNode, type RefObject } from "react"
import { cn } from "cn"

export function DropZone({
  inputRef,
  onFiles,
  accept,
  className,
  children,
}: {
  inputRef: RefObject<HTMLInputElement | null>
  onFiles: (files: File[]) => void
  accept: string
  className?: string
  children: ReactNode
}) {
  const [dragging, setDragging] = useState(false)
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault()
        setDragging(false)
        onFiles([...e.dataTransfer.files])
      }}
      className={cn(
        "flex rounded-lg border border-dashed bg-card transition-[border-color,background-color] duration-[120ms]",
        className,
        dragging && "border-primary bg-accent-soft"
      )}
    >
      {children}
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          onFiles([...(e.target.files ?? [])])
          e.target.value = ""
        }}
      />
    </div>
  )
}
