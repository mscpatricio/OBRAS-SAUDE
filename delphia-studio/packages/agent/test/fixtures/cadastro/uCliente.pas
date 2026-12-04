unit uCliente;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils;

type

  { TCliente: um cliente do cadastro }

  TCliente = class
  private
    FId: Integer;
    FNome: string;
    FEmail: string;
    FTelefone: string;
  public
    // Devolve a mensagem do primeiro problema encontrado, ou vazio se estiver tudo certo
    function Validar: string;
    property Id: Integer read FId write FId;
    property Nome: string read FNome write FNome;
    property Email: string read FEmail write FEmail;
    property Telefone: string read FTelefone write FTelefone;
  end;

implementation

{ TCliente }

function TCliente.Validar: string;
begin
  Result := '';
  if Trim(FNome) = '' then
    Result := 'Informe o nome do cliente.'
  else if (Trim(FEmail) <> '') and (Pos('@', FEmail) = 0) then
    Result := 'O e-mail informado não é válido.';
end;

end.
