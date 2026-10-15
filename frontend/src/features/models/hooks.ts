/** Model playground hook'u. */
import { useMutation } from "@tanstack/react-query"

import { playgroundChat } from "./api"

export const usePlaygroundChat = () => useMutation({ mutationFn: playgroundChat })
