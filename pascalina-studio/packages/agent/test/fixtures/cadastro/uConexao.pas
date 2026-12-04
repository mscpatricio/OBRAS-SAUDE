unit uConexao;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils, SQLDB, SQLite3Conn;

type

  { TConexao: abre o banco SQLite e guarda a conexão e a transação }

  TConexao = class
  private
    FConexao: TSQLite3Connection;
    FTransacao: TSQLTransaction;
  public
    constructor Create(const AArquivo: string);
    destructor Destroy; override;
    property Conexao: TSQLite3Connection read FConexao;
    property Transacao: TSQLTransaction read FTransacao;
  end;

implementation

{ TConexao }

constructor TConexao.Create(const AArquivo: string);
begin
  inherited Create;
  FConexao := TSQLite3Connection.Create(nil);
  FTransacao := TSQLTransaction.Create(nil);
  FConexao.DatabaseName := AArquivo;
  FConexao.Transaction := FTransacao;
  FConexao.Open;
end;

destructor TConexao.Destroy;
begin
  if FTransacao.Active then
    FTransacao.Commit;
  FConexao.Close;
  FTransacao.Free;
  FConexao.Free;
  inherited Destroy;
end;

end.
