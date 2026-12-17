"""Transport failures are bounded and never expose model bodies to users."""
import pytest
from privacyfidelity import policy_model as model


@pytest.mark.parametrize('status,body,message', [
    (302,b'secret redirect','could not complete'),
    (500,b'secret body','could not complete'),
    (200,b'x'*(model.MAX_RESPONSE+1),'size limit'),
    (200,b'not JSON secret','invalid data'),
    (200,b'[]','invalid response'),
])
def test_transport_rejects_bad_responses(monkeypatch,status,body,message):
    closed=[]
    class Socket:
        def close(self): closed.append('socket')
    class Response:
        def __init__(self): self.status=status
        def read(self,limit): return body[:limit]
        def close(self): closed.append('response')
    class Connection:
        def __init__(self,host,port,timeout):
            assert (host,port)==('127.0.0.1',11434)
            self.sock=Socket()
        def connect(self): pass
        def request(self,*args,**kwargs): pass
        def getresponse(self): return Response()
        def close(self): closed.append('connection')
    monkeypatch.setattr(model,'_Connection',Connection)
    with pytest.raises(model.ModelError,match=message) as error:
        model._request('/api/chat',{'model':model.MODEL})
    assert 'secret' not in str(error.value)
    assert set(closed)=={'socket','response','connection'}
