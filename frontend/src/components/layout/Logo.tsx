import { Link } from 'react-router'

export function Logo({ inverse = false }: { inverse?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2.5" aria-label="KrishiKavach home">
      <img src="/logo.svg" alt="" width={36} height={36} className="size-9" />
      <span className="flex flex-col leading-none">
        <span className={`text-lg font-bold ${inverse ? 'text-white' : 'text-leaf-dark'}`}>
          KrishiKavach
        </span>
        <span
          lang="kn"
          className={`text-sm font-semibold ${inverse ? 'text-turmeric' : 'text-leaf'}`}
        >
          ಕೃಷಿ ಕವಚ
        </span>
      </span>
    </Link>
  )
}
