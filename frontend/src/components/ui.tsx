import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as ScrollAreaPrimitive from "@radix-ui/react-scroll-area";
import * as SwitchPrimitive from "@radix-ui/react-switch";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

export function Button({
  className,
  variant = "default",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "default" | "outline" | "ghost" | "danger" | "gold";
}) {
  return (
    <button
      type={props.type ?? "button"}
      className={cn(
        "inline-flex cursor-pointer items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold tracking-wide transition-[background-color,border-color,color,box-shadow,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50",
        {
          "bg-[var(--vice-accent)] text-white shadow-[0_0_20px_var(--vice-accent-glow,rgba(var(--vice-accent-rgb),0.22))] hover:brightness-110":
            variant === "default",
          "border border-white/15 bg-white/[0.03] text-[#d7d1e6] hover:border-cyan/60 hover:bg-cyan/10 hover:text-cyan":
            variant === "outline",
          "bg-transparent text-muted hover:bg-white/5 hover:text-white":
            variant === "ghost",
          "border border-red/40 bg-red/10 text-red hover:bg-red/20":
            variant === "danger",
          "border border-gold/50 bg-gold/15 text-gold shadow-[0_0_18px_rgba(255,230,0,0.16)] hover:bg-gold/25":
            variant === "gold",
        },
        className
      )}
      {...props}
    />
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("vice-card rounded-xl", className)} {...props} />;
}

export function Badge({
  className,
  tone = "muted",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  tone?: "muted" | "pink" | "cyan" | "gold" | "green" | "red" | "accent";
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-medium tracking-wider",
        {
          "border-white/15 bg-white/[0.03] text-muted": tone === "muted",
          "border-pink/40 bg-pink/12 text-pink": tone === "pink",
          "border-cyan/40 bg-cyan/12 text-cyan": tone === "cyan",
          "border-gold/45 bg-gold/12 text-gold": tone === "gold",
          "border-green/40 bg-green/12 text-green": tone === "green",
          "border-red/40 bg-red/12 text-red": tone === "red",
          "border-[var(--vice-accent)]/45 bg-[var(--vice-accent)]/12 text-[var(--vice-accent)]": tone === "accent",
        },
        className
      )}
      {...props}
    />
  );
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "h-9 w-full rounded-lg border border-white/12 bg-black/30 px-3 text-xs text-white outline-none transition-[border-color,background-color] placeholder:text-muted/60 focus:border-cyan focus:bg-black/45",
        className
      )}
      {...props}
    />
  );
}

export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-lg border border-white/12 bg-black/30 p-3 text-xs text-white outline-none transition-[border-color,background-color] placeholder:text-muted/60 focus:border-cyan focus:bg-black/45",
        className
      )}
      {...props}
    />
  );
}

export function Progress({ value = 0 }: { value?: number }) {
  const safe = Math.max(0, Math.min(100, value));
  return (
    <div
      className="h-2 overflow-hidden rounded-full bg-white/10"
      role="progressbar"
      aria-valuenow={safe}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className="h-full origin-left rounded-full bg-gradient-to-r from-[var(--vice-accent)] via-pink to-cyan transition-transform duration-300"
        style={{ transform: `scaleX(${safe / 100})` }}
      />
    </div>
  );
}

export function Switch({
  checked,
  onCheckedChange,
  className,
  ariaLabel,
}: {
  checked: boolean;
  onCheckedChange: (value: boolean) => void;
  className?: string;
  ariaLabel?: string;
}) {
  return (
    <SwitchPrimitive.Root
      checked={checked}
      onCheckedChange={onCheckedChange}
      aria-label={ariaLabel}
      className={cn(
        "relative h-6 w-11 shrink-0 cursor-pointer rounded-full border transition-colors duration-150",
        checked ? "border-cyan bg-cyan/25" : "border-white/15 bg-black/40",
        className
      )}
    >
      <SwitchPrimitive.Thumb
        className={cn(
          "block h-4 w-4 rounded-full transition-transform duration-150",
          checked ? "translate-x-6 bg-cyan shadow-[0_0_12px_#00f0ff]" : "translate-x-1 bg-muted"
        )}
      />
    </SwitchPrimitive.Root>
  );
}

export function ScrollArea({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return (
    <ScrollAreaPrimitive.Root className={cn("min-h-0 overflow-hidden", className)}>
      <ScrollAreaPrimitive.Viewport className="h-full w-full">{children}</ScrollAreaPrimitive.Viewport>
      <ScrollAreaPrimitive.Scrollbar orientation="vertical" className="flex touch-none select-none p-0.5">
        <ScrollAreaPrimitive.Thumb className="flex-1 rounded-full bg-[var(--vice-accent)]/40" />
      </ScrollAreaPrimitive.Scrollbar>
    </ScrollAreaPrimitive.Root>
  );
}

export function Dialog({
  open,
  onOpenChange,
  children,
}: React.PropsWithChildren<{ open: boolean; onOpenChange: (open: boolean) => void }>) {
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      {children}
    </DialogPrimitive.Root>
  );
}

export function DialogContent({
  className,
  children,
}: React.PropsWithChildren<{ className?: string }>) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-[80] bg-[#05030a]/82 backdrop-blur-md" />
      <DialogPrimitive.Content
        className={cn(
          "fixed left-1/2 top-1/2 z-[90] max-h-[88vh] w-[calc(100%-32px)] max-w-xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto overscroll-contain rounded-2xl border border-[var(--vice-accent)]/40 bg-[#110c1d]/95 p-6 text-white shadow-[0_24px_100px_rgba(0,0,0,0.78),0_0_42px_rgba(var(--vice-accent-rgb),0.18)] outline-none",
          className
        )}
      >
        {children}
        <DialogPrimitive.Close
          className="absolute right-4 top-4 inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-muted transition-colors hover:border-cyan/50 hover:text-white"
          aria-label="Close dialog"
        >
          <X size={14} />
        </DialogPrimitive.Close>
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

export function DialogHeader({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return <div className={cn("pr-10", className)}>{children}</div>;
}

export function DialogTitle({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return <DialogPrimitive.Title className={cn("font-display text-xl font-bold", className)}>{children}</DialogPrimitive.Title>;
}

export function DialogDescription({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return <DialogPrimitive.Description className={cn("mt-1.5 text-xs text-muted", className)}>{children}</DialogPrimitive.Description>;
}

export function Tabs({
  value,
  onValueChange,
  className,
  children,
}: React.PropsWithChildren<{ value: string; onValueChange: (value: string) => void; className?: string }>) {
  return (
    <TabsPrimitive.Root value={value} onValueChange={onValueChange} className={className}>
      {children}
    </TabsPrimitive.Root>
  );
}

export function TabsList({ className, children }: React.PropsWithChildren<{ className?: string }>) {
  return <TabsPrimitive.List className={cn("grid rounded-xl border border-white/10 bg-black/30 p-1", className)}>{children}</TabsPrimitive.List>;
}

export function TabsTrigger({
  value,
  className,
  children,
}: React.PropsWithChildren<{ value: string; className?: string }>) {
  return (
    <TabsPrimitive.Trigger
      value={value}
      className={cn(
        "cursor-pointer rounded-lg px-3 py-2 text-xs font-medium text-muted transition-[background-color,color] data-[state=active]:bg-[var(--vice-accent)]/18 data-[state=active]:text-[var(--vice-accent)]",
        className
      )}
    >
      {children}
    </TabsPrimitive.Trigger>
  );
}

export function ViceAvatar({
  src,
  name,
  className,
}: {
  src?: string;
  name: string;
  className?: string;
}) {
  const [failed, setFailed] = React.useState(false);
  const cleanName = (name || "?").trim();
  const initials = cleanName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.slice(0, 1).toUpperCase())
    .join("") || "?";

  // Only load local same-origin /assets/* or /media/* images to eliminate external ORB/CORP console errors.
  const isSafeLocalSrc = Boolean(src && (src.startsWith("/assets/") || src.startsWith("/media/")));

  if (isSafeLocalSrc && !failed) {
    return (
      <div className={cn("avatar shrink-0 overflow-hidden ring-1 ring-white/15", className)}>
        <img
          src={src}
          alt={cleanName}
          className="h-full w-full object-cover"
          onError={() => setFailed(true)}
        />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "avatar shrink-0 overflow-hidden border border-white/15 text-xs tracking-wider shadow-[0_0_16px_rgba(var(--vice-accent-rgb),0.25)]",
        className
      )}
      aria-label={cleanName}
    >
      {initials}
    </div>
  );
}
