import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

export const buttonVariants = cva(
  'inline-flex min-h-12 items-center justify-center gap-2 rounded-md px-5 text-base font-semibold whitespace-nowrap transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-5 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        primary: 'bg-leaf text-white hover:bg-leaf-dark',
        accent: 'bg-turmeric text-ink hover:bg-[#d4a106]',
        outline: 'border-2 border-leaf bg-white text-leaf hover:bg-leaf-light',
        ghost: 'text-leaf hover:bg-leaf-light',
        danger: 'bg-alert text-white hover:bg-[#912018]',
        link: 'min-h-0 px-0 text-leaf underline underline-offset-4 hover:text-leaf-dark',
      },
      size: {
        md: '',
        sm: 'min-h-10 px-3 text-sm',
        lg: 'min-h-14 px-7 text-lg',
        icon: 'size-12 px-0',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)

export function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: ComponentProps<'button'> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return <Comp className={cn(buttonVariants({ variant, size }), className)} {...props} />
}
