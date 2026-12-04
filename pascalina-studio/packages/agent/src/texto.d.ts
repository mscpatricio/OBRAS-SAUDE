// Os prompts sao arquivos .md lidos como texto pelo Vite (IDE e testes).
declare module '*.md?raw' {
  const texto: string;
  export default texto;
}
