unit uRepositorioCliente;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils, Generics.Collections, SQLDB, uCliente;

type
  TListaClientes = TObjectList<TCliente>;

  { TRepositorioCliente: grava e lê clientes na tabela clientes }

  TRepositorioCliente = class
  private
    FConexao: TSQLConnection;
    function NovaConsulta(const ASql: string): TSQLQuery;
  public
    // A conexão vem de fora: o repositório não sabe onde fica o banco
    constructor Create(AConexao: TSQLConnection);
    procedure CriarTabela;
    procedure Inserir(ACliente: TCliente);
    procedure Atualizar(ACliente: TCliente);
    procedure Excluir(AId: Integer);
    // Quem chama é dono da lista devolvida e deve liberá-la
    function Listar: TListaClientes;
  end;

implementation

{ TRepositorioCliente }

constructor TRepositorioCliente.Create(AConexao: TSQLConnection);
begin
  inherited Create;
  FConexao := AConexao;
end;

function TRepositorioCliente.NovaConsulta(const ASql: string): TSQLQuery;
begin
  Result := TSQLQuery.Create(nil);
  Result.DataBase := FConexao;
  Result.Transaction := FConexao.Transaction;
  Result.SQL.Text := ASql;
end;

procedure TRepositorioCliente.CriarTabela;
begin
  FConexao.ExecuteDirect(
    'CREATE TABLE IF NOT EXISTS clientes (' +
    'id INTEGER PRIMARY KEY AUTOINCREMENT, ' +
    'nome TEXT NOT NULL, ' +
    'email TEXT, ' +
    'telefone TEXT)');
  FConexao.Transaction.Commit;
end;

procedure TRepositorioCliente.Inserir(ACliente: TCliente);
var
  Consulta: TSQLQuery;
begin
  Consulta := NovaConsulta('INSERT INTO clientes (nome, email, telefone) VALUES (:nome, :email, :telefone)');
  try
    Consulta.ParamByName('nome').AsString := ACliente.Nome;
    Consulta.ParamByName('email').AsString := ACliente.Email;
    Consulta.ParamByName('telefone').AsString := ACliente.Telefone;
    Consulta.ExecSQL;
    FConexao.Transaction.Commit;
  finally
    Consulta.Free;
  end;
  // O SQLite informa o id gerado pela última inserção
  Consulta := NovaConsulta('SELECT last_insert_rowid() AS id');
  try
    Consulta.Open;
    ACliente.Id := Consulta.FieldByName('id').AsInteger;
  finally
    Consulta.Free;
  end;
end;

procedure TRepositorioCliente.Atualizar(ACliente: TCliente);
var
  Consulta: TSQLQuery;
begin
  Consulta := NovaConsulta('UPDATE clientes SET nome = :nome, email = :email, telefone = :telefone WHERE id = :id');
  try
    Consulta.ParamByName('nome').AsString := ACliente.Nome;
    Consulta.ParamByName('email').AsString := ACliente.Email;
    Consulta.ParamByName('telefone').AsString := ACliente.Telefone;
    Consulta.ParamByName('id').AsInteger := ACliente.Id;
    Consulta.ExecSQL;
    FConexao.Transaction.Commit;
  finally
    Consulta.Free;
  end;
end;

procedure TRepositorioCliente.Excluir(AId: Integer);
var
  Consulta: TSQLQuery;
begin
  Consulta := NovaConsulta('DELETE FROM clientes WHERE id = :id');
  try
    Consulta.ParamByName('id').AsInteger := AId;
    Consulta.ExecSQL;
    FConexao.Transaction.Commit;
  finally
    Consulta.Free;
  end;
end;

function TRepositorioCliente.Listar: TListaClientes;
var
  Consulta: TSQLQuery;
  Cliente: TCliente;
begin
  Result := TListaClientes.Create(True);
  Consulta := NovaConsulta('SELECT id, nome, email, telefone FROM clientes ORDER BY nome');
  try
    Consulta.Open;
    while not Consulta.EOF do
    begin
      Cliente := TCliente.Create;
      Cliente.Id := Consulta.FieldByName('id').AsInteger;
      Cliente.Nome := Consulta.FieldByName('nome').AsString;
      Cliente.Email := Consulta.FieldByName('email').AsString;
      Cliente.Telefone := Consulta.FieldByName('telefone').AsString;
      Result.Add(Cliente);
      Consulta.Next;
    end;
  finally
    Consulta.Free;
  end;
end;

end.
