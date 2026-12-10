import * as ProgressPrimitive from "@radix-ui/react-progress"
import * as SwitchPrimitive from "@radix-ui/react-switch"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"
import React from "react"
import { cn } from "@/lib/utils"

const buttonVariants = cva("inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50", { variants: { variant: { default: "bg-primary text-primary-foreground hover:bg-primary/90", outline: "border bg-background hover:bg-accent", ghost: "hover:bg-accent", destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90" }, size: { default: "h-9 px-4 py-2", sm: "h-8 rounded-md px-3", icon: "h-9 w-9" } }, defaultVariants: { variant: "default", size: "default" } })
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> { asChild?: boolean }
export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, asChild, ...props }, ref) => { const Comp = asChild ? Slot : "button"; return <Comp ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} /> })
Button.displayName = "Button"

export const Card = ({className, ...props}: React.HTMLAttributes<HTMLDivElement>) => <div className={cn("rounded-lg border bg-card text-card-foreground shadow-sm", className)} {...props}/>
export const CardHeader = ({className, ...props}: React.HTMLAttributes<HTMLDivElement>) => <div className={cn("flex flex-col space-y-1.5 p-5", className)} {...props}/>
export const CardTitle = ({className, ...props}: React.HTMLAttributes<HTMLHeadingElement>) => <h3 className={cn("text-lg font-semibold leading-none tracking-tight", className)} {...props}/>
export const CardContent = ({className, ...props}: React.HTMLAttributes<HTMLDivElement>) => <div className={cn("p-5 pt-0", className)} {...props}/>
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({className,...props},ref)=><input ref={ref} className={cn("flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm outline-none focus:ring-2 focus:ring-ring",className)} {...props}/>); Input.displayName="Input"
export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(({className,...props},ref)=><textarea ref={ref} className={cn("flex min-h-24 w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm outline-none focus:ring-2 focus:ring-ring",className)} {...props}/>); Textarea.displayName="Textarea"
export const Badge = ({className,...props}:React.HTMLAttributes<HTMLDivElement>)=><div className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold",className)} {...props}/>
export function Progress({value=0,className}:{value?:number;className?:string}) { return <ProgressPrimitive.Root className={cn("relative h-2 w-full overflow-hidden rounded-full bg-secondary",className)} value={value}><ProgressPrimitive.Indicator className="h-full bg-primary transition-all" style={{transform:`translateX(-${100-value}%)`}}/></ProgressPrimitive.Root> }
export function Switch({checked,onCheckedChange}:{checked:boolean;onCheckedChange:(v:boolean)=>void}) { return <SwitchPrimitive.Root checked={checked} onCheckedChange={onCheckedChange} className="h-5 w-9 rounded-full bg-input data-[state=checked]:bg-primary"><SwitchPrimitive.Thumb className="block h-4 w-4 translate-x-0.5 rounded-full bg-background shadow transition-transform data-[state=checked]:translate-x-[18px]"/></SwitchPrimitive.Root> }
