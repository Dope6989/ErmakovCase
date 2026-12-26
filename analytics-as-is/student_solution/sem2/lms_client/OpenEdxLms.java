import java.io.IOException;
import java.util.List;

// Open edX platform: its course list API is public (no token needed).
public class OpenEdxLms implements Lms {
    private final String url;

    public OpenEdxLms(String url) {
        this.url = stripTrailingSlash(url);
    }

    @Override
    public String getName() {
        return "Open edX";
    }

    @Override
    public List<String> getCourses() throws LmsException {
        String requestUrl = url + "/api/courses/v1/courses/?page_size=100";

        String body;
        try {
            body = Net.get(requestUrl);
        } catch (IOException e) {
            throw new LmsException(reason(e));
        } catch (IllegalArgumentException e) {
            throw new LmsException("bad URL");
        }

        return Net.values(body, "name");
    }

    private static String stripTrailingSlash(String value) {
        if (value == null) {
            return "";
        }
        String result = value;
        while (result.endsWith("/")) {
            result = result.substring(0, result.length() - 1);
        }
        return result;
    }

    private static String reason(IOException e) {
        String message = e.getMessage();
        if (message != null && message.startsWith("HTTP ")) {
            return message;
        }
        if ("interrupted".equals(message)) {
            return "interrupted";
        }
        return "no connection";
    }
}
