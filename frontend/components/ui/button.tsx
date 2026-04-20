import * as React from "react"
import { cn } from "@/lib/utils"

type Variant = "default" | "outline" | "ghost" | "destructive"
type Size = "default" | "sm" | "icon"

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
}

const variantClasses: Record<Variant, string> = {
  default: "bg-zinc-100 text-zinc-900 hover:bg-white",
  outline: "border border-zinc-700 bg-transparent text-zinc-200 hover:bg-zinc-800 hover:text-white",
  ghost: "bg-transparent text-zinc-300 hover:bg-zinc-800 hover:text-white",
  destructive: "bg-red-600 text-white hover:bg-red-500",
}

const sizeClasses: Record<Size, string> = {
  default: "h-11 px-4 text-sm",
  sm: "h-11 px-3 text-xs",
  icon: "h-11 w-11",
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", size = "default", ...props }, ref) => (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-500",
        "disabled:pointer-events-none disabled:opacity-50",
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  ),
)
Button.displayName = "Button"
