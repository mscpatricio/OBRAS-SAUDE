# Toolchain embarcada

Esta pasta recebe o Lazarus (com `lazbuild`, a LCL e o FPC) que vai dentro do instalador.
Ela não é versionada. Estrutura esperada:

```
resources/toolchain/
└── lazarus/
    ├── lazbuild(.exe)
    ├── lcl/ components/ packager/ ...
    └── fpc/<versão>/bin/<cpu-os>/fpc(.exe)
```

Em desenvolvimento a IDE usa, nesta ordem: a pasta apontada pela pessoa nas preferências,
esta pasta e, por fim, o Lazarus instalado no sistema. Rode `pnpm toolchain` para ver qual foi encontrada.
