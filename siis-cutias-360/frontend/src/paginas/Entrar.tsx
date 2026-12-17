import { FormEvent, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { entrar, ESTATICO, get } from '../servicos/api'

type Demo = { login: string; nome: string; perfil: string }
const DESCRICAO: Record<string, string> = {
  gestor: 'Vê tudo, inclusive listas com nomes',
  coord_aps: 'Listas nominais das duas equipes',
  vigilancia: 'Agravos, vacinas e listas nominais',
  farmacia: 'Estoque e compras, sem nomes de pacientes',
  planejamento: 'Prestação de contas e repasses',
  equipe: 'Só a lista da própria equipe',
  conselho: 'Só números agregados, nunca nomes',
  admin_ti: 'Módulos, cargas e registros de acesso',
}

export default function Entrar() {
  const [usuarios, setUsuarios] = useState<Demo[]>([])
  const [login, setLogin] = useState('gestor')
  const [senha, setSenha] = useState(ESTATICO ? 'demo' : '')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const nav = useNavigate()
  useEffect(() => {
    document.title = 'Entrar · SIIS Cutias 360'
    get<Demo[]>('/usuarios-demo').then(setUsuarios).catch(() => setUsuarios([]))
  }, [])

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setErro('')
    setEnviando(true)
    try {
      await entrar(login, senha)
      nav('/')
    } catch {
      setErro('Usuário ou senha não conferem. Na demonstração, a senha de todos os perfis é “demo”.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main id="conteudo" className="min-h-dvh grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <section className="bg-accent text-on-accent px-6 sm:px-12 py-10 lg:py-16 flex flex-col justify-between gap-10">
        <div className="flex items-center gap-3">
          <img src="icone.svg" alt="" width={36} height={36} className="rounded-[9px]" />
          <span className="font-semibold">SIIS Cutias 360</span>
        </div>
        <div className="max-w-[34rem]">
          <h1 className="font-serif text-[2.25rem] sm:text-[2.75rem] leading-[1.1] font-semibold tracking-[-0.015em] [text-wrap:balance]">
            Os sistemas do SUS de Cutias lidos juntos, num só lugar.
          </h1>
          <p className="mt-5 text-[1.0625rem] leading-relaxed opacity-90 max-w-[46ch]">
            Atenção Primária, vigilância, repasses, prestação de contas e compras: o SIIS lê os dados oficiais, cruza as fontes e mostra o que precisa de decisão nesta semana.
          </p>
        </div>
        <dl className="grid grid-cols-3 gap-4 max-w-[30rem] text-caption">
          <div><dt className="opacity-80">Moradores</dt><dd className="num text-[1.375rem] font-semibold">4.461</dd></div>
          <div><dt className="opacity-80">Equipes de saúde da família</dt><dd className="num text-[1.375rem] font-semibold">2</dd></div>
          <div><dt className="opacity-80">Fontes públicas lidas</dt><dd className="num text-[1.375rem] font-semibold">12</dd></div>
        </dl>
      </section>

      <section className="px-6 sm:px-12 py-10 lg:py-16 flex items-center">
        <form onSubmit={enviar} className="w-full max-w-[30rem] mx-auto space-y-6">
          <div>
            <h2 className="text-section font-semibold">Entrar na demonstração</h2>
            <p className="text-ink-2 mt-1">Escolha um perfil para ver o que cada pessoa da secretaria enxerga. A senha é <strong className="font-semibold">demo</strong>.</p>
          </div>
          <fieldset>
            <legend className="rotulo mb-2">Perfil</legend>
            <div className="grid sm:grid-cols-2 gap-2">
              {(usuarios.length ? usuarios : [{ login: 'gestor', nome: 'Secretário(a) de Saúde', perfil: 'gestor' }]).map((u) => (
                <label key={u.login} className={`card px-3 py-2.5 cursor-pointer flex gap-2.5 items-start ${login === u.login ? 'ring-2 ring-accent' : 'hover:bg-hover'}`}>
                  <input type="radio" name="perfil" value={u.login} checked={login === u.login} onChange={() => setLogin(u.login)} className="mt-1 accent-[var(--color-accent)]" />
                  <span className="min-w-0">
                    <span className="block font-medium leading-snug">{u.nome}</span>
                    <span className="block text-caption text-ink-3 leading-snug">{DESCRICAO[u.perfil] ?? u.perfil}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <div>
            <label htmlFor="senha" className="rotulo block mb-1.5">Senha</label>
            <input id="senha" type="password" className="campo w-full" value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="current-password" required aria-describedby={erro ? 'erro-entrar' : undefined} />
          </div>
          {erro && <p id="erro-entrar" role="alert" className="text-bad">{erro}</p>}
          <button className="btn btn-primario w-full" disabled={enviando}>{enviando ? 'Entrando…' : 'Entrar'}</button>
          <p className="text-caption text-ink-3">Demonstração com dados públicos reais de Cutias (AP). Nomes de pessoas, estoque e planos de ação são fictícios e aparecem marcados.</p>
        </form>
      </section>
    </main>
  )
}
