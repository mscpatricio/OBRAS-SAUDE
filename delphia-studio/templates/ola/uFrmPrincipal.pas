unit uFrmPrincipal;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils, Forms, Controls, Graphics, Dialogs, StdCtrls;

type

  { TFrmPrincipal }

  TFrmPrincipal = class(TForm)
    btnSaudar: TButton;
    edtNome: TEdit;
    lblNome: TLabel;
    lblSaudacao: TLabel;
    procedure btnSaudarClick(Sender: TObject);
  private
    function MontarSaudacao(const ANome: string): string;
  end;

var
  FrmPrincipal: TFrmPrincipal;

implementation

{$R *.lfm}

{ TFrmPrincipal }

procedure TFrmPrincipal.btnSaudarClick(Sender: TObject);
begin
  lblSaudacao.Caption := MontarSaudacao(edtNome.Text);
end;

function TFrmPrincipal.MontarSaudacao(const ANome: string): string;
begin
  // Sem nome digitado, a saudacao vai para o mundo
  if Trim(ANome) = '' then
    Result := 'Olá, mundo!'
  else
    Result := 'Olá, ' + Trim(ANome) + '!';
end;

end.
