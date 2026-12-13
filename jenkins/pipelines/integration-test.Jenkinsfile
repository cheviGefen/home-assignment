// integration-test: run the published app and Nginx images together, with Nginx exposed on
// this machine only, and verify that a request through the proxy reaches the app.

pipeline {
    agent any

    options {
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timeout(time: 10, unit: 'MINUTES')
        // Nginx is published on a fixed port, so two runs at once would clash: one waits for the other.
        disableConcurrentBuilds()
    }

    environment {
        APP_IMAGE = 'chevihome/docker-lister:latest'
        NGINX_IMAGE = 'chevihome/nginx-proxy:latest'
        // Names include the build number, so they never clash with containers an earlier run left behind.
        NETWORK = "integration-test-${env.BUILD_NUMBER}"
        APP_CONTAINER = "integration-test-app-${env.BUILD_NUMBER}"
        NGINX_CONTAINER = "integration-test-nginx-${env.BUILD_NUMBER}"
        // Jenkins runs in a container, where "localhost" is the container itself.
        // Docker Desktop gives every container this name for the machine it runs on.
        LOCAL_MACHINE = 'host.docker.internal'
        // Nginx is published on this port of 127.0.0.1 only.
        NGINX_PORT = '8081'
    }

    stages {
        stage('Pull') {
            steps {
                // Test the images build-app and build-nginx actually pushed.
                sh 'docker pull "$APP_IMAGE"'
                sh 'docker pull "$NGINX_IMAGE"'
            }
        }

        stage('Run') {
            steps {
                sh 'docker network create "$NETWORK"'
                // No published port: the app is reachable only through Nginx, as "app" (see nginx/default.conf).
                sh 'docker run -d --name "$APP_CONTAINER" --network "$NETWORK" --network-alias app -v /var/run/docker.sock:/var/run/docker.sock --group-add 0 "$APP_IMAGE"'
                // Published on 127.0.0.1 only: reachable from this machine, not from the network.
                sh 'docker run -d --name "$NGINX_CONTAINER" --network "$NETWORK" -p "127.0.0.1:$NGINX_PORT:80" "$NGINX_IMAGE"'
            }
        }

        stage('Verify') {
            steps {
                // Each check is one command; the first that fails fails the stage.
                sh '''
                    url="http://$LOCAL_MACHINE:$NGINX_PORT"

                    # 1. Nginx is published on 127.0.0.1 only, not on every network interface.
                    test "$(docker port "$NGINX_CONTAINER" 80/tcp)" = "127.0.0.1:$NGINX_PORT"

                    # 2. Requests pass through Nginx to the app. Until the app is up Nginx answers 502, so retry.
                    curl --fail --silent --show-error --retry 10 --retry-delay 1 --retry-all-errors "$url/health"

                    # 3. The app lists the running containers, this run's Nginx among them.
                    curl --fail --silent --show-error "$url/containers" | grep --only-matching "$NGINX_CONTAINER"

                    # 4. Nginx injected the client's IP into the request headers.
                    curl --fail --silent --show-error "$url/request-info" | grep '"x_real_ip":"[0-9]'
                '''
            }
        }
    }

    post {
        // Leave nothing behind on the Docker host: no containers, no network, no images.
        always {
            sh '''
                docker rm --force "$NGINX_CONTAINER" "$APP_CONTAINER" > /dev/null 2>&1 || true
                docker network rm "$NETWORK" > /dev/null 2>&1 || true
                docker rmi "$APP_IMAGE" "$NGINX_IMAGE" > /dev/null 2>&1 || true
            '''
        }
    }
}
