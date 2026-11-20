import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as ScrollAreaPrimitive from "@radix-ui/react-scroll-area";
import * as SwitchPrimitive from "@radix-ui/react-switch";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { cn } from "@/lib/utils";

export function Button({ className, variant = "default", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "default" | "outline" | "ghost" | "danger" }) {
  return <button className={cn("inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-bold transition-all disabled:cursor-not-allowed disabled:opacity-50", {
    "bg-pink text-white shadow-[0_0_18px_rgba(255,46,147,.25)] hover:bg-pink/85": variant === "default",
    "border border-line bg-transparent text-muted hover:border-cyan hover:text-cyan": variant === "outline",
    "bg-transparent text-muted hover:bg-white/5 hover:text-white": variant === "ghost",
    "border border-red/40 bg-red/10 text-red hover:bg-red/20": variant === "danger",
  }, className)} {...props} />;
}
export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) { return <div className={cn("rounded-xl border border-line bg-panel/80 shadow-[0_10px_30px_rgba(0,0,0,.18)]", className)} {...props} />; }
export function Badge({ className, tone = "muted", ...props }: React.HTMLAttributes<HTMLSpanElement> & { tone?: "muted" | "pink" | "cyan" | "gold" | "green" }) { return <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-1 font-mono text-[10px] uppercase tracking-wider", {
  "border-line text-muted": tone === "muted", "border-pink/40 bg-pink/10 text-pink": tone === "pink",
  "border-cyan/40 bg-cyan/10 text-cyan": tone === "cyan", "border-gold/40 bg-gold/10 text-gold": tone === "gold",
  "border-green/40 bg-green/10 text-green": tone === "green",
}, className)} {...props} />; }
export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) { return <input className={cn("h-9 w-full rounded-lg border border-line bg-black/20 px-3 text-xs text-white outline-none placeholder:text-muted/60 focus:border-cyan", className)} {...props} />; }
export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) { return <textarea className={cn("w-full rounded-lg border border-line bg-black/20 p-3 text-xs text-white outline-none placeholder:text-muted/60 focus:border-cyan", className)} {...props} />; }
export function Progress({ value = 0 }: { value?: number }) { return <div className="h-2 overflow-hidden rounded-full bg-white/5"><div className="h-full rounded-full bg-gradient-to-r from-pink to-cyan transition-all" style={{ width: `${value}%` }} /></div>; }
export function Switch({ checked, onCheckedChange, className }: { checked: boolean; onCheckedChange: (value: boolean) => void; className?: string }) {
  return <SwitchPrimitive.Root checked={checked} onCheckedChange={onCheckedChange} className={cn("relative h-6 w-11 shrink-0 cursor-pointer rounded-full border transition-colors", checked ? "border-cyan bg-cyan/20" : "border-line bg-black/30", className)}><SwitchPrimitive.Thumb className={cn("block h-4 w-4 rounded-full transition-transform", checked ? "translate-x-6 bg-cyan shadow-[0_0_12px_#00f0ff]" : "translate-x-1 bg-muted")} /></SwitchPrimitive.Root>;
}
export function ScrollArea({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return <ScrollAreaPrimitive.Root className={cn("min-h-0 overflow-hidden", className)}><ScrollAreaPrimitive.Viewport className="h-full w-full">{children}</ScrollAreaPrimitive.Viewport><ScrollAreaPrimitive.Scrollbar orientation="vertical" className="flex touch-none select-none p-0.5"><ScrollAreaPrimitive.Thumb className="flex-1 rounded-full bg-pink/40" /></ScrollAreaPrimitive.Scrollbar></ScrollAreaPrimitive.Root>;
}
export function Dialog({ open, onOpenChange, children }: React.PropsWithChildren<{ open: boolean; onOpenChange: (open: boolean) => void }>) { return <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>{children}</DialogPrimitive.Root>; }
export function DialogContent({ className, children }: React.PropsWithChildren<{ className?: string }>) { return <DialogPrimitive.Portal><DialogPrimitive.Overlay className="fixed inset-0 z-[80] bg-[#05030A]/80 backdrop-blur-sm" /><DialogPrimitive.Content className={cn("fixed left-1/2 top-1/2 z-[90] max-h-[88vh] w-[calc(100%-32px)] max-w-xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border border-pink/30 bg-[#110C1D] p-6 text-white shadow-[0_24px_100px_rgba(0,0,0,.75),0_0_40px_rgba(255,46,147,.12)] outline-none", className)}>{children}<DialogPrimitive.Close className="absolute right-4 top-4 cursor-pointer rounded-md px-2 py-1 text-xs text-muted hover:text-white" aria-label="Close dialog">Close</DialogPrimitive.Close></DialogPrimitive.Content></DialogPrimitive.Portal>; }
export function DialogHeader({ className, children }: React.PropsWithChildren<{ className?: string }>) { return <div className={cn("pr-12", className)}>{children}</div>; }
export function DialogTitle({ className, children }: React.PropsWithChildren<{ className?: string }>) { return <DialogPrimitive.Title className={cn("text-xl font-bold", className)}>{children}</DialogPrimitive.Title>; }
export function DialogDescription({ className, children }: React.PropsWithChildren<{ className?: string }>) { return <DialogPrimitive.Description className={cn("mt-2 text-sm text-muted", className)}>{children}</DialogPrimitive.Description>; }
export function Tabs({ value, onValueChange, className, children }: React.PropsWithChildren<{ value: string; onValueChange: (value: string) => void; className?: string }>) { return <TabsPrimitive.Root value={value} onValueChange={onValueChange} className={className}>{children}</TabsPrimitive.Root>; }
export function TabsList({ className, children }: React.PropsWithChildren<{ className?: string }>) { return <TabsPrimitive.List className={cn("grid rounded-xl border border-line bg-black/20 p-1", className)}>{children}</TabsPrimitive.List>; }
export function TabsTrigger({ value, className, children }: React.PropsWithChildren<{ value: string; className?: string }>) { return <TabsPrimitive.Trigger value={value} className={cn("cursor-pointer rounded-lg px-3 py-2 text-xs text-muted transition data-[state=active]:bg-pink/15 data-[state=active]:text-pink", className)}>{children}</TabsPrimitive.Trigger>; }
