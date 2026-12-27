import { useEffect, useState } from "react"

/** Değer `delay` ms değişmeden durunca verilir (yazarken her harfte istek atılmasın). */
export function useDebounced<T>(value: T, delay: number) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return settled
}
