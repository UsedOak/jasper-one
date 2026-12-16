import type {ComponentProps} from "react"
import {Slot} from "@radix-ui/react-slot"
import {cva} from "class-variance-authority"

// Local shadcn/ui button pattern, adapted to the Jasper design tokens.
const styles = cva("inline-flex items-center justify-center gap-2 rounded-xl min-h-11 px-3 font-semibold disabled:opacity-60", {
  variants: {variant: {primary: "bg-blue-600 text-white hover:bg-blue-700 w-full", ghost: "ghost"}},
  defaultVariants: {variant: "ghost"}
})
export function Button({asChild,variant,...props}: ComponentProps<"button"> & {
  asChild?: boolean, variant?: "ghost"|"primary"
}) {
  const Tag = asChild ? Slot : "button"
  return <Tag className={styles({variant})} {...props}/>
}
