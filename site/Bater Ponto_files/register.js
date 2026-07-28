var finguerPrintEnabled = false;
var webcamIsAvailable = false;
var submitting = false;
var showModal = false;
var finguerPrintBasePath = 'http://localhost:8123/rest/fingerprint';
var targetEndpoint = '/Tangerino/ws/autorizaDipositivoWS/verifica/web/empregador/';
var funcionario;
var lat = null;
var lng = null;
var loadingRegistraPonto = Ladda.create(document.querySelector('#registraPonto'));
var $codigoEmpregador = $('#codigoEmpregador');
var $codigoPin = $('#codigoPin');
var $cpfColaborador = $('#cpf');
var $tokenCaptcha = null;
var $loginUnificadoMessage = $('#loginUnificadoMessage');

function setToastrOption() {
  toastr.options = {
    "closeButton": true,
    "debug": false,
    "newestOnTop": false,
    "progressBar": true,
    "positionClass": "toast-top-right",
    "preventDuplicates": true,
    "onclick": null,
    "showDuration": "300",
    "hideDuration": "1000",
    "timeOut": "7500",
    "extendedTimeOut": "1000",
    "showEasing": "swing",
    "hideEasing": "linear",
    "showMethod": "fadeIn",
    "hideMethod": "fadeOut"
  }
}

setToastrOption();

function toggleLoginUnificadoInputError(toggle) {
  $codigoEmpregador.toggleClass('login-unificado-input-error', toggle);
  $codigoPin.toggleClass('login-unificado-input-error', toggle);
}

function hideLoginUnificadoWarning() {
  if (!($loginUnificadoMessage.length)) {
    return;
  }

  $loginUnificadoMessage.hide();
  toggleLoginUnificadoInputError(false);
}

function showLoginUnificadoWarning() {
  if (!($loginUnificadoMessage.length)) {
    return false;
  }

  loadingRegistraPonto.stop();

  $loginUnificadoMessage.show();
  toggleLoginUnificadoInputError(true);

  return true;
}

$("#codigoPin").keyup(function (event) {
  if (event.keyCode === 13) {
    $('#registraPonto').click();
  }
});

$(document).unbind("keyup").keyup(function (event) {
  var code = event.which;
  if (showModal && code === 13) {
    $("#btn-modal-confirm").click();
  }
});

$(document).ready(function () {


  if ($('.hiddenIsInternalPage').val() === "true" && $('.hiddenCodigoEmpregador').val()) {
    $codigoEmpregador.val($('.hiddenCodigoEmpregador').val());
    $codigoEmpregador.prop('disabled', 'disabled');
  }

  document.getElementById('formValidacaoSegundaEtapa').style.display = "none";
  document.getElementById('formCodigoEmpregadorPin').style.display = "inline";

  readCodigoEmpregadorLocalStorage();
  writeCodigoEmpregadorLocalStorage();
  submitFormEvent();
  requestDeviceAuthorization();
  checkWebcamIsAvailable();
  onCloseModalEvent();
  resetPin();
  submitBtnContinuarForm();
  hideLoginUnificadoWarning();
  });

function onCloseModalEvent() {
  $('.modal-captura-foto').on('hidden.bs.modal', function () {
    showModal = false;
  });
}

function checkLocationIsAvaibled() {
  if (!!navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(function (position) {
      lat = position.coords.latitude;
      lng = position.coords.longitude;
    });
  }
}

function checkWebcamIsAvailable(functionResult) {
  navigator.getMedia = (
    navigator.getUserMedia ||
    navigator.webkitGetUserMedia ||
    navigator.mozGetUserMedia ||
    navigator.msGetUserMedia ||
    navigator.mediaDevices && navigator.mediaDevices.getUserMedia);

  if (!navigator.getMedia) {
    return
  }

  navigator.getMedia({video: true}, function () {

    webcamIsAvailable = true;
    if (functionResult) {
      functionResult();
    }

  }, function () {

    webcamIsAvailable = false;
    if (functionResult) {
      functionResult();
    }

  });
}

function submitFormEvent() {
  $('#registraPonto').click(function () {

    if (!validForm()) {
      return;
    }

    verificaExigenciaCpfRegistroPonto();

  });
}

function verificaExigenciaCpfRegistroPonto() {
  $.ajax({
    url: '/Tangerino/ws/fingerprintWS/funcionario/empregador/' + $codigoEmpregador.val() + '/pin/' + $codigoPin.val(),
    beforeSend: function (xhr) {
      xhr.setRequestHeader('EMPREGADOR', $codigoEmpregador.val());
      xhr.setRequestHeader('pin', $codigoPin.val());
    }

  }).done(function (response) {
    funcionario = response.funcionario;

    if (funcionario && funcionario.loginUnificado) {
      // a mensagem de login não é exibida na pagina interna
      if (showLoginUnificadoWarning()) {
        return false;
      }
    } else {
      hideLoginUnificadoWarning();
    }

    // if (response.status === "ERROR") {
    //   toastr['error']('Colaborador não encontrado! Verifique o Código do Empregador e o PIN', '');
    //   return false;
    // }

    if ((funcionario && funcionario.exigeCpfRegistroPonto && funcionario.possuiCpf) || !funcionario) {

      document.getElementById('formValidacaoSegundaEtapa').style.display = "inline";
      document.getElementById('formCodigoEmpregadorPin').style.display = "none";
      return true;

    } else{
      checkWebCam();
    }

  });
}

function submitBtnContinuarForm() {
  $('.btnContinuar').click(function () {
    if (!$('.cpf').val()) {
      toastr['warning']('', 'Preencha o CPF para continuar!');
      $('.cpf').focus();
      return false;

    }else{
      let parent = window.parent;
      let perfilUsuario = $(parent.document.querySelector('#perfilUsuario')).textContent
      let employeeData = $(parent.document.querySelector('.hiddenEmployeeData')).val();
      if (employeeData) {
        let valueData = JSON.parse(employeeData);
        parent.dataLayer.push({
          'event': 'click',
          'userId': valueData.codeReference,
          'pageTitle': 'EditBaterPontoPage | Bater Ponto',
          'companyCode': valueData.organizationCodeReference,
          'userProfile': perfilUsuario || valueData.userProfile,
          'accountStatus': valueData.accountStatus,
          'elementName': 'botao_Continuar'
        })
      }
      validaCpfRegistroPonto();
    }

  });
}

function validaCpfRegistroPonto() {
  const cpfInformado = $('.cpf').val().replace(/[^0-9]/g, '');
  if(funcionario == null) {
    toastr['error']('', 'Código do Empregador, PIN ou CPF inválido.');
    $('.cpf').focus();
    return false
  }
  $.ajax({
    url: '/Tangerino/ws/fingerprintWS/funcionario/' + funcionario.id + '/documento/' + cpfInformado,
    beforeSend: function (xhr) {
      xhr.setRequestHeader('EMPREGADOR', $codigoEmpregador.val());
      xhr.setRequestHeader('pin', $codigoPin.val());
    }
  }).done(function (response) {

    if (response.documentoValido) {
      checkWebCam();
      setTimeout(() => {
        resetCPF();
      }, 2000);
    } else {
      toastr['error']('', 'Código do Empregador, PIN ou CPF inválido.');
      $('.cpf').focus();

      resetCPF();
      resetPin();
      document.getElementById('formValidacaoSegundaEtapa').style.display = "none";
      document.getElementById('formCodigoEmpregadorPin').style.display = "inline";
      return false;
    }

  });
}

function checkWebCam(){

  checkWebcamIsAvailable(function () {
    loadingRegistraPonto.start();
    findEmployeeByPin();
  });

}


function findEmployeeByPin() {
  $.ajax({
    url: '/Tangerino/ws/fingerprintWS/funcionario/empregador/' + $codigoEmpregador.val() + '/pin/' + $codigoPin.val(),
    beforeSend: function (xhr) {
      xhr.setRequestHeader('EMPREGADOR', $codigoEmpregador.val());
      xhr.setRequestHeader('pin', $codigoPin.val());
    }

  }).done(function (response) {
    funcionario = response.funcionario;

    if (funcionario && funcionario.exigeLocalizacaoWeb) {
      checkLocationIsAvaibled();
    }

    if (webcamIsAvailable && funcionario && funcionario.exigeFotoWeb) {
      validateDeviceId();
    } else {
      checkFingerprintServerStatus(funcionario);
    }

  });
}


function startFingerprintCapture() {
  if (finguerPrintEnabled) {
    $('#buttonFinguerPrint').addClass('hovered');
    $('#buttonFinguerPrint').removeClass('hide');

    $.ajax({
      url: finguerPrintBasePath + '/iniciar'
    }).done(function () {
      toastr['info']('Mantenha seu dedo cadastrado sobre o leitor biométrico!', '');
      extractFingerprint();
    }).fail(function () {
      toastr['error']('Não foi possível se conectar ao leitor biométrico!', '');
      stopFingerprintCapture();
      loadingRegistraPonto.stop();
    });
  } else {
    registraPonto(false);
  }
}

function readCodigoEmpregadorLocalStorage() {
  var codigoEmpregador = $('.hiddenCodigoEmpregador').val() || localStorage.getItem('codigoEmpregadorTangerino');
  if (codigoEmpregador) {
    $codigoEmpregador.val(codigoEmpregador.toUpperCase());
  }

  var deviceId = localStorage.getItem('codigoDispositivo');
  if ('app.tangerino.com.br' === window.location.hostname && deviceId) {
    document.cookie = "_tngDeviceId=" + deviceId + "; domain=.tangerino.com.br; path=/";
  }
}

function writeCodigoEmpregadorLocalStorage() {
  if ($('.hiddenCodigoEmpregador').val()) {
    localStorage.setItem('codigoEmpregadorTangerino', $('.hiddenCodigoEmpregador').val());
  }

  $codigoEmpregador.change(function () {
    var codigoEmpregador = $('.hiddenCodigoEmpregador').val() || $codigoEmpregador.val();
    if (codigoEmpregador) {
      localStorage.setItem('codigoEmpregadorTangerino', codigoEmpregador.toUpperCase());
    }
  });

  var deviceId = localStorage.getItem('codigoDispositivo');
  if ('app.tangerino.com.br' === window.location.hostname && deviceId) {
    document.cookie = "_tngDeviceId=" + deviceId + "; domain=.tangerino.com.br; path=/";
  }
}

function checkFingerprintServerStatus(funcionario) {

  if (funcionario && funcionario.exigeFingerPrint) {
    $.ajax({
      url: finguerPrintBasePath + '/status',
      timeout: 2000
    }).done(function (data) {
      if (data && data.status && data.status === 'OK') {
        $('#buttonFinguerPrint').show(550);
        finguerPrintEnabled = true;
      } else {
        $('#buttonFinguerPrint').hide(550);
        finguerPrintEnabled = false;
      }
    }).fail(function () {
      $('#buttonFinguerPrint').hide();
    }).always(function () {
      validateDeviceId();
    });

    return;
  }

  validateDeviceId();
}

function validateDeviceId() {

  $.ajax({
    url: '/Tangerino/ws/autorizaDipositivoWS/verifica/web/empregador/' + $codigoEmpregador.val() + '/pin/' + $codigoPin.val(),
    method: 'POST',
    data: JSON.stringify({
      deviceId: localStorage.getItem('codigoDispositivo')
    }),
    contentType: "application/json; charset=utf-8",
    dataType: "json"
  }).done(function (deviceOptions) {

    if (deviceOptions.status === 'ERROR') {
      toastr['error'](deviceOptions.msg, '');
      loadingRegistraPonto.stop();
      return;
    }

    if (!deviceOptions.allowAll && deviceOptions.areadyRequest) {
      toastr['warning']('Já existe uma solicitação em aberto para este navegador! Verifique com seu empregador.', '');
      loadingRegistraPonto.stop();
      resetPin();
      return;
    }

    if (deviceOptions.denyAll) {
      toastr['error']('Colaborador não autorizado a bater ponto via web. Favor entrar em contato com seu gestor.', '');
      loadingRegistraPonto.stop();
      resetPin();
      return;
    }

    if (!deviceOptions.allowAll && !deviceOptions.areadyRequest) {
      console.log(deviceOptions);
      console.log(deviceOptions.deviceAuthorized);
      $('.modal-solicata-autorizacao').modal('show');
      if (deviceOptions.deviceAuthorized) {
        $("#device-name-container").hide();
      }
      loadingRegistraPonto.stop();
      return;
    }

    if (funcionario.id && funcionario.exigeFingerPrint
      && (funcionario.fingerPrintTemplateLeft || funcionario.fingerPrintTemplateRight)) {
      startFingerprintCapture();
      loadingRegistraPonto.stop();
      return;
    }

    if (webcamIsAvailable && funcionario && funcionario.exigeFotoWeb) {
      startPhotoCapture();
      loadingRegistraPonto.stop();
      return;
    }

    registraPonto(false);
  });
}

function requestDeviceAuthorization() {
  $('#btn-request-authorization').click(function () {

    var $deviceName = $('#device-name');
    if (!$deviceName.val() && $("#device-name-container").is(":visible")) {
      toastr['warning']('Defina o Nome do Dispositivo antes de Prosseguir!', '');
      return;
    }

    $.ajax({
      url: '/Tangerino/ws/autorizaDipositivoWS/registra/web/empregador/' + $codigoEmpregador.val() + '/pin/' + $codigoPin.val(),
      method: 'POST',
      data: JSON.stringify({
        nome: $deviceName.val(),
        navegador: navigator.userAgent,
        deviceId: localStorage.getItem('codigoDispositivo')
      }),
      contentType: "application/json; charset=utf-8",
      dataType: "json"
    }).done(function (device) {

      if (device.id) {
        localStorage.setItem('codigoDispositivo', device.id);
        document.cookie = "_tngDeviceId=" + device.id + "; domain=.tangerino.com.br; path=/";
      }

      $('.modal-solicata-autorizacao').modal('hide');
      toastr['success']('Solicitação enviada com sucesso!', '');
      resetPin();

    });
  });
}

function stopFingerprintCapture() {
  $('#buttonFinguerPrint').removeClass('hovered');
  $('#buttonFinguerPrint').addClass('hide');
  $.ajax({
    url: finguerPrintBasePath + '/finalizar',
    dataType: "json",
    contentType: "application/json",
    timeout: 2000
  }).done(function () {
    console.log("StopFingerprintCapture: Sucsess!");
  });
}

function extractFingerprint() {
  $.ajax({
    url: finguerPrintBasePath + '/extrair'
  }).done(function (data) {
    if (data && data.template) {
      stopFingerprintCapture();
      validateFingerprintTemplate(data.template);

    } else {
      extractFingerprint();
    }
  });
}

function validateFingerprintTemplate(digitalCapturada) {
  $.ajax({
    url: finguerPrintBasePath + '/validar',
    method: 'POST',
    data: JSON.stringify({
      digitalCapturada: digitalCapturada,
      digitaisCadastradas: [
        funcionario.fingerPrintTemplateRight || '',
        funcionario.fingerPrintTemplateLeft || ''
      ]
    }),
    contentType: "application/json; charset=utf-8",
    dataType: "json"
  }).done(function (data) {
    if (data && data.valid) {
      registraPonto(true);
    } else {
      loadingRegistraPonto.stop();
      toastr['error']('Biometria não corresponde ao cadastro do Colaborador!', '');
    }
  }).fail(function () {
    loadingRegistraPonto.stop();
    toastr['error']('Biometria não corresponde ao cadastro do Colaborador!', '');
  });
}

function registraPonto(validFingerprint, extracPhoto) {
  toastr.clear();

  if (!funcionario || !funcionario.id) {
    loadingRegistraPonto.stop();
    toastr['error']('Colaborador não encontrado! Verifique o Código do Empregador e o PIN', '');
    resetPin();
    return;
  }

  var picture = (extracPhoto || funcionario.exigeFotoWeb) ? getBase64Image(document.getElementById("snap")) : '';
  if((extracPhoto || funcionario.exigeFotoWeb) && (picture === null || picture === '' || picture === undefined)) {
    toastr['error']('Falha na captura da imagem. Não foi possível capturar a imagem. Tente novamente.', '');
    loadingRegistraPonto.stop();
    return;
  }

  if (!submitting) {
    submitting = true;
    $.ajax({
      url: '/Tangerino/ws/pontoWS/ponto/sincronizacaoPontos/1.2',
      method: 'POST',
      beforeSend: function (xhr) {
        xhr.setRequestHeader('EMPREGADOR', $codigoEmpregador.val().toUpperCase());
        xhr.setRequestHeader('pin', $codigoPin.val());
        xhr.setRequestHeader('funcionarioid', funcionario.id);
        xhr.setRequestHeader('USERNAME', funcionario.id);
        xhr.setRequestHeader('authorization', 'Basic ' + window.btoa(funcionario.id + ":" + $codigoEmpregador.val().toUpperCase()));
        xhr.setRequestHeader('Content-Type', 'application/json');
      },
      data: JSON.stringify({
        horaInicio: $('.labelRelogioDataHoraAtual').text(),
        deviceId: localStorage.getItem('codigoDispositivo'),
        offline: 'false',
        codigoEmpregador: $codigoEmpregador.val().toUpperCase(),
        pin: $codigoPin.val(),
        horaFim: '',
        tipo: 'WEB',
        foto: picture,
        intervalo: '',
        validFingerprint: validFingerprint,
        versao: 'registra-ponto-fingerprint',
        plataforma: 'WEB',
        funcionarioId: funcionario.id,
        idAtividade: 6,
        latitude: funcionario.exigeLocalizacaoWeb ? lat : null,
        longitude: funcionario.exigeLocalizacaoWeb ? lng : null,
        recaptcha: $tokenCaptcha
      })
    }).done(function (data) {
      if (data && data.sucesso) {
        toastr['success']('', data.friendlyMessage || data.mensagemDetalhada || data.mensagem);
      } else {
        toastr['warning'](data.detalhes, data.mensagem);
      }

      setTimeout(function () {
        loadingRegistraPonto.stop();
        submitting = false;
      }, 3000);

      resetPin();
      // grecaptcha.reset();
      document.getElementById('formValidacaoSegundaEtapa').style.display = "none";
      document.getElementById('formCodigoEmpregadorPin').style.display = "inline";

    }).fail(function (jqXHR, textStatus, errorThrown) {

      toastr['error'](
        `Erro ao registrar o ponto: ${textStatus} - ${errorThrown}`,
        'Falha na Requisição'
      );
      console.error('Detalhes do erro:', {
        status: jqXHR.status,
        responseText: jqXHR.responseText
      });

      sendLog({ message: 'Erro ao registrar ponto', status: jqXHR.status, responseText: jqXHR.responseText, errorThrown });

      setTimeout(function () {
        loadingRegistraPonto.stop();
        submitting = false;
      }, 3000);
    });
  }
}

function sendLog(message) {
  $.ajax({
    url: '/Tangerino/ws/logTangerinoWS',
    method: 'POST',
    beforeSend: function (xhr) {
      xhr.setRequestHeader('Content-Type', 'application/json');
    },
    data: JSON.stringify(message)
  }).fail(function (jqXHR, textStatus, errorThrown) {
    console.log('Erro ao enviar log:', {
      jqXHR, textStatus, errorThrown
    });
  });
}

function validForm() {
  if (!$codigoEmpregador.val()) {
    toastr['warning']('', 'Preencha seu Código de Empregador antes de prosseguir!');
    $codigoEmpregador.focus();
    return false;
  }

  if ($codigoEmpregador.val().length !== 5) {
    toastr['warning']('', 'O Código de Empregador informado não é válido!');
    $codigoEmpregador.focus();
    return false;
  }

  if (!$codigoPin.val()) {
    toastr['warning']('', 'Preencha seu PIN antes de prosseguir!');
    $codigoPin.focus();
    return false;
  }

  if (!(/^\w+$/.test($codigoPin.val()))) {
    toastr['warning']('', 'O Código PIN informado não é válido!');
    $codigoPin.focus();
    return false;
  }
  return true;
}

function getBase64Image(img) {
  var canvas = document.querySelector("canvas");
  var ctx = canvas.getContext("2d");

  ctx.drawImage(img, 10, 10);
  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);

  const desvioPadrao = calculateDeviation(imageData);
  if (desvioPadrao < 10) {
    return null;
  }
  return canvas.toDataURL();
}

function calculateDeviation(imageData) {
  const data = imageData.data;
  const intensidades = [];

  for (let i = 0; i < data.length; i += 4) {
    const r = data[i];
    const g = data[i + 1];
    const b = data[i + 2];
    const intensidade = 0.299 * r + 0.587 * g + 0.114 * b;
    intensidades.push(intensidade);
  }

  const media = intensidades.reduce((soma, val) => soma + val, 0) / intensidades.length;
  const variancia = intensidades.reduce((soma, val) => soma + (val - media) ** 2, 0) / intensidades.length;
  return Math.sqrt(variancia);
}

function startPhotoCapture() {
  showModal = true;
  $('.modal-captura-foto').modal('show');
  $('.capture-photo-container').show(650);

  var video = document.querySelector('#camera-stream');
  var error_message = document.querySelector('#error-message');
  var image = document.querySelector('#snap');

  navigator.getMedia = (
    navigator.getUserMedia ||
    navigator.webkitGetUserMedia ||
    navigator.mozGetUserMedia ||
    navigator.msGetUserMedia ||
    navigator.mediaDevices && navigator.mediaDevices.getUserMedia);


  if (!navigator.getMedia) {
    displayErrorMessage("Este navegador não suporta o uso da câmera.");
  } else {
    // Request the camera.
    navigator.getMedia({
        video: true
      }, function (stream) { // Success Callback
        video.srcObject = stream;
        video.play();
        video.onplay = function () {
          showVideo();
        };
      }, function (err) { // Error Callback
        displayErrorMessage("Erro ao acessar o stream da câmera: " + err.name, err);
      }
    );
  }

  function showVideo() {
    hideUI();
    video.classList.add("visible");
  }

  function displayErrorMessage(error_msg, error) {
    error = error || "";
    if (error) {
      console.error(error);
    }

    error_message.innerText = error_msg;

    hideUI();
    error_message.classList.add("visible");
  }


  function hideUI() {
    video.classList.remove("visible");
    error_message.classList.remove("visible");
  }

  $('#btn-modal-confirm').off('click').on('click', function (e) {
    e.preventDefault();

    var snap = takeSnapshot();

    image.setAttribute('src', snap);
    image.classList.add("visible");
    video.pause();

    registraPonto(false, true);

    clearCanvas();
    $('.modal-captura-foto').modal('hide');
    showModal = false;

    image.setAttribute('src', "");
    image.classList.remove("visible");
    video.play();
  });

  function takeSnapshot() {
    var hidden_canvas = document.querySelector('canvas'),
      context = hidden_canvas.getContext('2d');

    var width = video.videoWidth,
      height = video.videoHeight;

    if (width && height) {
      hidden_canvas.width = width;
      hidden_canvas.height = height;

      context.drawImage(video, 0, 0, width, height);
      return hidden_canvas.toDataURL('image/png');
    }
  }

  function clearCanvas() {
    var hidden_canvas = document.querySelector('canvas');
    var context = hidden_canvas.getContext('2d');
    context.clearRect(0, 0, hidden_canvas.width, hidden_canvas.height);
  }
}

function resetPin() {
  $codigoPin.val('')
}

function resetCPF() {
  $cpfColaborador.val('')
}

function resetCodigoEmpregador() {
  if ($('.hiddenIsInternalPage').val() !== "true") {
    $codigoEmpregador.val('');
  }
}

$(document).ready(function() {
  $('.cpf').mask('999.999.999-99');
});
