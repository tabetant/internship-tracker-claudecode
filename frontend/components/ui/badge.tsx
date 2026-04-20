import * as React from "react"
import { cn } from "@/lib/utils"

type Variant = "default" | "success" | "warning" | "danger" | "outline"

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: Variant
}

const variantClasses: Record<Variant, string> = {
  default: "bg-zinc-800 text-zinc-200 border-zinc-700",
  success: "bg-green-500/15 text-green-400 border-green-500/30",
  warning: "bg-yellow-500/15 text-yellow-400 border-yellow-500/30",
  danger: "bg-red-500/15 text-red-400 border-red-500/30",
  outline: "border-zinc-700 text-zinc-300",
}

export function Badge({ className, variant = "default", ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold tabular-nums",
        variantClasses[variant],
        className,
      )}
      {...props}
    />
  )
}
