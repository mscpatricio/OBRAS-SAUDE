unit uFrmPrincipal;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils, Forms, Controls, Graphics, Dialogs, StdCtrls, DB, DBGrids, SQLDB,
  uCliente, uConexao, uRepositorioCliente;

type

  { TFrmPrincipal: cadastro de clientes }

  TFrmPrincipal = class(TForm)
    btnExcluir: TButton;
    btnNovo: TButton;
    btnSalvar: TButton;
    edtEmail: TEdit;
    edtNome: TEdit;
    edtTelefone: TEdit;
    grdClientes: TDBGrid;
    lblEmail: TLabel;
    lblNome: TLabel;
    lblTelefone: TLabel;
    procedure btnExcluirClick(Sender: TObject);
    procedure btnNovoClick(Sender: TObject);
    procedure btnSalvarClick(Sender: TObject);
    procedure FormCreate(Sender: TObject);
    procedure FormDestroy(Sender: TObject);
  private
    FConexao: TConexao;
    FRepositorio: TRepositorioCliente;
    FConsulta: TSQLQuery;
    FFonte: TDataSource;
    FIdAtual: Integer;
    procedure AoMudarRegistro(Sender: TObject; Field: TField);
    procedure Recarregar;
    procedure LimparCampos;
  end;

var
  FrmPrincipal: TFrmPrincipal;

implementation

{$R *.lfm}

{ TFrmPrincipal }

procedure TFrmPrincipal.FormCreate(Sender: TObject);
begin
  FConexao := TConexao.Create(ExtractFilePath(ParamStr(0)) + 'clientes.db');
  FRepositorio := TRepositorioCliente.Create(FConexao.Conexao);
  FRepositorio.CriarTabela;
  FConsulta := TSQLQuery.Create(Self);
  FConsulta.DataBase := FConexao.Conexao;
  FConsulta.Transaction := FConexao.Transacao;
  FConsulta.SQL.Text := 'SELECT id, nome, email, telefone FROM clientes ORDER BY nome';
  FFonte := TDataSource.Create(Self);
  FFonte.DataSet := FConsulta;
  FFonte.OnDataChange := AoMudarRegistro;
  grdClientes.DataSource := FFonte;
  Recarregar;
end;

procedure TFrmPrincipal.FormDestroy(Sender: TObject);
begin
  FConsulta.Close;
  FRepositorio.Free;
  FConexao.Free;
end;

procedure TFrmPrincipal.Recarregar;
begin
  FConsulta.Close;
  FConsulta.Open;
end;

procedure TFrmPrincipal.LimparCampos;
begin
  FIdAtual := 0;
  edtNome.Clear;
  edtEmail.Clear;
  edtTelefone.Clear;
  edtNome.SetFocus;
end;

procedure TFrmPrincipal.AoMudarRegistro(Sender: TObject; Field: TField);
begin
  // Mostra nos campos o cliente selecionado na grade
  if FConsulta.IsEmpty then
    Exit;
  FIdAtual := FConsulta.FieldByName('id').AsInteger;
  edtNome.Text := FConsulta.FieldByName('nome').AsString;
  edtEmail.Text := FConsulta.FieldByName('email').AsString;
  edtTelefone.Text := FConsulta.FieldByName('telefone').AsString;
end;

procedure TFrmPrincipal.btnNovoClick(Sender: TObject);
begin
  LimparCampos;
end;

procedure TFrmPrincipal.btnSalvarClick(Sender: TObject);
var
  Cliente: TCliente;
  Problema: string;
begin
  Cliente := TCliente.Create;
  try
    Cliente.Id := FIdAtual;
    Cliente.Nome := Trim(edtNome.Text);
    Cliente.Email := Trim(edtEmail.Text);
    Cliente.Telefone := Trim(edtTelefone.Text);
    Problema := Cliente.Validar;
    if Problema <> '' then
    begin
      ShowMessage(Problema);
      Exit;
    end;
    if Cliente.Id = 0 then
      FRepositorio.Inserir(Cliente)
    else
      FRepositorio.Atualizar(Cliente);
  finally
    Cliente.Free;
  end;
  Recarregar;
end;

procedure TFrmPrincipal.btnExcluirClick(Sender: TObject);
begin
  if FIdAtual = 0 then
    Exit;
  if MessageDlg('Excluir o cliente selecionado?', mtConfirmation, [mbYes, mbNo], 0) <> mrYes then
    Exit;
  FRepositorio.Excluir(FIdAtual);
  LimparCampos;
  Recarregar;
end;

end.
