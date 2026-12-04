unit uAutoteste;

{$mode delphi}{$H+}

interface

// Exercita as regras e o banco sem abrir janela; devolve 0 se tudo passou.
// O resultado vai para o arquivo autoteste.log, na pasta do executável.
function RodarAutoteste: Integer;

implementation

uses
  Classes, SysUtils, uCliente, uConexao, uRepositorioCliente;

function RodarAutoteste: Integer;
var
  Registro: TStringList;
  Arquivo: string;
  Conexao: TConexao;
  Repositorio: TRepositorioCliente;
  Cliente: TCliente;
  Lista: TListaClientes;

  procedure Conferir(ACondicao: Boolean; const ADescricao: string);
  begin
    if ACondicao then
      Registro.Add('OK    ' + ADescricao)
    else
    begin
      Registro.Add('FALHA ' + ADescricao);
      Result := 1;
    end;
  end;

begin
  Result := 0;
  Registro := TStringList.Create;
  Arquivo := GetTempDir + 'cadastro-autoteste.db';
  DeleteFile(Arquivo);
  try
    try
      Conexao := TConexao.Create(Arquivo);
      try
        Repositorio := TRepositorioCliente.Create(Conexao.Conexao);
        Cliente := TCliente.Create;
        try
          Repositorio.CriarTabela;
          Conferir(Cliente.Validar <> '', 'cliente sem nome é recusado');
          Cliente.Nome := 'Maria Souza';
          Cliente.Email := 'maria@exemplo.com';
          Conferir(Cliente.Validar = '', 'cliente com nome e e-mail é aceito');
          Repositorio.Inserir(Cliente);
          Conferir(Cliente.Id > 0, 'inserir devolve o id');
          Cliente.Telefone := '(11) 99999-0000';
          Repositorio.Atualizar(Cliente);
          Lista := Repositorio.Listar;
          try
            Conferir((Lista.Count = 1) and (Lista[0].Telefone = '(11) 99999-0000'), 'listar traz o cliente atualizado');
          finally
            Lista.Free;
          end;
          Repositorio.Excluir(Cliente.Id);
          Lista := Repositorio.Listar;
          try
            Conferir(Lista.Count = 0, 'excluir remove o cliente');
          finally
            Lista.Free;
          end;
        finally
          Cliente.Free;
          Repositorio.Free;
        end;
      finally
        Conexao.Free;
      end;
    except
      on E: Exception do
      begin
        Registro.Add('FALHA exceção: ' + E.Message);
        Result := 1;
      end;
    end;
    DeleteFile(Arquivo);
    if Result = 0 then
      Registro.Add('AUTOTESTE OK')
    else
      Registro.Add('AUTOTESTE FALHOU');
    Registro.SaveToFile(ExtractFilePath(ParamStr(0)) + 'autoteste.log');
  finally
    Registro.Free;
  end;
end;

end.
