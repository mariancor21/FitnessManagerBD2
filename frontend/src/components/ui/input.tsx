import * as React from 'react'
import { cn } from '@/lib/utils'
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, type, ...props }, ref) => <input type={type} ref={ref} className={cn('flex min-h-12 w-full rounded-xl border border-border bg-background px-4 py-3 text-base outline-none placeholder:text-muted focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50', className)} {...props} />)
Input.displayName = 'Input'
