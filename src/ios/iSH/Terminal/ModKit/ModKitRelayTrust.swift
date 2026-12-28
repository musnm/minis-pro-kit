import Foundation
import Security
import CryptoKit

// A fresh immutable trust policy per account/operation. Pins supplement the
// system chain and hostname checks; they never replace them.
final class ModKitRelayTrust: NSObject, URLSessionTaskDelegate {
    let host: String
    let pin: String?
    static func normalizedPin(for account: MMKRelayAccount) throws -> String? {
        guard account.requiresPinnedCert else { return nil }
        guard let url=URL(string:account.baseURL),url.scheme?.lowercased()=="https",
              let value=account.pinnedCertSHA256?.trimmingCharacters(in:.whitespacesAndNewlines).lowercased(),
              value.utf8.count==64,value.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else {
            throw MMKRelayError.pinningFailed
        }
        return value
    }
    init(account: MMKRelayAccount) throws {
        host=try MMKRelayClient.validate(account.baseURL).host!.lowercased()
        pin=try Self.normalizedPin(for:account)
        super.init()
    }
    func urlSession(_ session: URLSession,task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,newRequest request: URLRequest,
                    completionHandler: @escaping(URLRequest?)->Void) {
        let origin=task.originalRequest?.url
        let sameOrigin=request.url?.scheme==origin?.scheme
            && request.url?.host?.lowercased()==host && request.url?.port==origin?.port
        completionHandler(sameOrigin ? request:nil)
    }
    func urlSession(_ session: URLSession,task: URLSessionTask,
                    didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping(URLSession.AuthChallengeDisposition,URLCredential?)->Void) {
        guard challenge.protectionSpace.authenticationMethod==NSURLAuthenticationMethodServerTrust,
              let pin else { completionHandler(.performDefaultHandling,nil);return }
        guard challenge.protectionSpace.host.lowercased()==host,
              let trust=challenge.protectionSpace.serverTrust,SecTrustEvaluateWithError(trust,nil),
              let chain=SecTrustCopyCertificateChain(trust) as? [SecCertificate],let leaf=chain.first else {
            completionHandler(.cancelAuthenticationChallenge,nil);return
        }
        let hash=SHA256.hash(data:SecCertificateCopyData(leaf) as Data).map { String(format:"%02x",$0) }.joined()
        if hash==pin { completionHandler(.useCredential,URLCredential(trust:trust)) }
        else { completionHandler(.cancelAuthenticationChallenge,nil) }
    }
}
